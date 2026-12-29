from .render import main   # kept apart: worker processes cannot import from __main__

if __name__ == "__main__":
    main()
