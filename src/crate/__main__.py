from crate import pipeline
from crate.cli import main

if __name__ == "__main__":
    pipeline.stop_with_stdin()
    main()
