---
title: Phone remote
summary: Play, pause, skip and pick what plays from a phone on the same Wi-Fi as your Mac. Nothing to install on the phone.
---

## Turn it on

1. Press <kbd>F2</kbd> to open Setup.
2. Tick **Control Crate from a phone on the same Wi-Fi** and choose **OK**.
3. The **Phone remote** dialog opens with a QR code. Point your phone's camera at it and tap the link.

The phone opens the remote in its browser and pairs by itself. In Safari, **Share** then **Add to Home Screen** gives it an icon.

While the remote is on, the bottom right of the screen shows its address and pairing code, such as `Phone: your-mac.local:7275/remote · code 123456 · QR`. Click it to open the dialog again.

Crate remembers the choice. Next time it opens, the remote is on again if you left it on.

## Pair without the camera

Open the address the dialog shows in the phone's browser and enter the 6-digit code. If the first address doesn't load, try the second, which uses your Mac's IP address.

After 5 wrong codes, Crate stops taking codes for a minute and makes a new one. The dialog and the bottom right show it.

## What the phone can do

- Play and pause, go to the previous or next track, and tap the bar to jump within a track.
- Set the volume.
- Start any crate with tracks in it. With Shuffle on, it starts at a random track.
- Start any mix that's been made.

The phone shows what's playing and how far in. Crate's window has to be open on the Mac: if it isn't, the phone says so and nothing happens.

## Forget phones

A paired phone stays paired, even when the remote goes off and on. To take that away, for a lost phone, open the **Phone remote** dialog and choose **Forget phones**. Every phone is unpaired, phones showing the remote drop back to the code screen, and the code changes.

## Turn it off

Untick the box in Setup. Phones showing the remote say `can't reach Crate`. Paired phones stay paired for next time.

## On your network

The remote listens on port 7275 on every network your Mac is on. Pages and commands travel unencrypted over your Wi-Fi, so use it on a network you trust. Only a paired phone can play, pause or see what's playing. It answers only addresses ending in `.local`, IP addresses and `localhost`, so a website can't reach it through your browser. Nothing goes over the internet.

If another app is using port 7275, Setup can't turn the remote on and says so. Quit that app, or start Crate with [`CRATE_REMOTE_PORT`](../reference/environment.md#crate-remote-port) set to another port.

## See also

- [Settings](../reference/settings.md)
- [Runs](runs.md)
