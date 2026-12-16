use std::ffi::CStr;
use std::sync::OnceLock;
use std::{mem, panic, ptr};

use objc2::ffi::class_addMethod;
use objc2::rc::Retained;
use objc2::runtime::{AnyClass, AnyObject, Imp, Sel};
use objc2::{msg_send, sel};

use crate::quitting::Reply;

type Decide = Box<dyn Fn() -> Reply + Send + Sync>;
type ShouldTerminate = extern "C" fn(*mut AnyObject, Sel, *mut AnyObject) -> usize;

const APPLICATION: &CStr = c"NSApplication";
const SHOULD_TERMINATE_TYPES: &CStr = c"Q@:@";

static DECIDE: OnceLock<Decide> = OnceLock::new();

pub fn ask_first(decide: impl Fn() -> Reply + Send + Sync + 'static) -> Result<(), &'static str> {
    DECIDE.set(Box::new(decide)).map_err(|_| "it was already set up")?;
    let delegate: Option<Retained<AnyObject>> = unsafe { msg_send![&*application()?, delegate] };
    hook(&*delegate.ok_or("NSApplication has no delegate")?)
}

pub fn application() -> Result<Retained<AnyObject>, &'static str> {
    let application = AnyClass::get(APPLICATION).ok_or("AppKit isn't loaded")?;
    let app: Option<Retained<AnyObject>> = unsafe { msg_send![application, sharedApplication] };
    app.ok_or("there's no NSApplication")
}

fn hook(delegate: &AnyObject) -> Result<(), &'static str> {
    add(delegate.class())?;
    let responds: bool = unsafe { msg_send![delegate, respondsToSelector: sel!(applicationShouldTerminate:)] };
    responds.then_some(()).ok_or("its delegate doesn't respond to applicationShouldTerminate: even after adding it")
}

fn add(class: &AnyClass) -> Result<(), &'static str> {
    let imp = unsafe { mem::transmute::<ShouldTerminate, Imp>(should_terminate) };
    let added = unsafe {
        class_addMethod(ptr::from_ref(class).cast_mut(), sel!(applicationShouldTerminate:), imp, SHOULD_TERMINATE_TYPES.as_ptr())
    };
    added.as_bool().then_some(()).ok_or("its delegate already answers applicationShouldTerminate:")
}

extern "C" fn should_terminate(_: *mut AnyObject, _: Sel, _: *mut AnyObject) -> usize {
    panic::catch_unwind(|| DECIDE.get().map_or(Reply::Now, |decide| decide())).unwrap_or(Reply::Now) as usize
}

#[cfg(test)]
mod tests {
    use std::sync::atomic::{AtomicUsize, Ordering};

    use objc2::ClassType;
    use objc2::ffi::method_getTypeEncoding;
    use objc2::runtime::{Bool, ClassBuilder, NSObject};

    use super::*;

    fn throwaway(name: &CStr) -> &'static AnyClass {
        ClassBuilder::new(name, NSObject::class()).expect("a class name no other test uses").register()
    }

    fn refusing(name: &CStr) -> &'static AnyClass {
        extern "C" fn responds(_: &AnyObject, _: Sel, _: Sel) -> Bool {
            Bool::NO
        }
        let mut builder = ClassBuilder::new(name, NSObject::class()).expect("a class name no other test uses");
        unsafe { builder.add_method(sel!(respondsToSelector:), responds as extern "C" fn(_, _, _) -> _) };
        builder.register()
    }

    fn delegate(class: &AnyClass) -> Retained<AnyObject> {
        unsafe { msg_send![class, new] }
    }

    fn answer(class: &AnyClass) -> usize {
        unsafe { msg_send![&*delegate(class), applicationShouldTerminate: ptr::null_mut::<AnyObject>()] }
    }

    #[test]
    fn declares_the_types_appkit_calls_it_with() {
        let class = throwaway(c"CrateTerminateTypes");
        add(class).expect("added");
        let method = class.instance_method(sel!(applicationShouldTerminate:)).expect("the added method");
        assert_eq!(unsafe { CStr::from_ptr(method_getTypeEncoding(method)) }, c"Q@:@");
    }

    #[test]
    fn refuses_a_delegate_that_already_answers() {
        let class = throwaway(c"CrateTerminateTwice");
        assert_eq!(add(class), Ok(()));
        assert_eq!(add(class), Err("its delegate already answers applicationShouldTerminate:"));
    }

    #[test]
    fn quits_until_crate_decides_then_answers_as_it_decides() {
        static ASKED: AtomicUsize = AtomicUsize::new(0);
        let class = throwaway(c"CrateTerminateDecides");
        add(class).expect("added");
        assert_eq!(answer(class), Reply::Now as usize);
        let installed = DECIDE.set(Box::new(|| {
            ASKED.fetch_add(1, Ordering::SeqCst);
            Reply::Cancel
        }));
        assert!(installed.is_ok());
        assert_eq!(answer(class), Reply::Cancel as usize);
        assert_eq!(ASKED.load(Ordering::SeqCst), 1);
    }

    #[test]
    fn says_so_when_the_delegate_still_will_not_answer() {
        let cases = [
            (throwaway(c"CrateTerminateAnswers"), Ok(())),
            (refusing(c"CrateTerminateRefuses"), Err("its delegate doesn't respond to applicationShouldTerminate: even after adding it")),
        ];
        for (class, expected) in cases {
            assert_eq!(hook(&delegate(class)), expected, "{:?}", class.name());
        }
    }
}
