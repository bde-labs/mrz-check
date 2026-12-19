import os
import sys


USAGE = "usage: mrz-check <file>\n"


def main():
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ("-h", "--help"):
        sys.stdout.write(USAGE + "Check one saved MRZ data element.\n")
        return 0
    if len(args) != 1 or (args[0].startswith("-") and args[0] != "-"):
        sys.stderr.write(USAGE)
        return 2

    try:
        fd = os.open(args[0], os.O_RDONLY)
        try:
            data = os.read(fd, 65)
        finally:
            os.close(fd)
    except OSError:
        sys.stdout.write("error unreadable\n")
        return 1

    if len(data) > 64:
        error = "too-large"
    else:
        if data.endswith(b"\n"):
            data = data[:-1]
        error = None
        total = 0
        for index, char in enumerate(data):
            if 48 <= char <= 57:
                value = char - 48
            elif 65 <= char <= 90:
                value = char - 65 + 10
            elif char == 60:
                value = 0
            else:
                error = "bad-char"
                break
            if index < len(data) - 1:
                total += value * (7, 3, 1)[index % 3]
        if error is None:
            if len(data) < 2:
                error = "bad-length"
            elif not 48 <= data[-1] <= 57:
                error = "bad-digit"
            elif total % 10 != data[-1] - 48:
                error = "bad-check"
    if error is not None:
        sys.stdout.write("error " + error + "\n")
        return 1
    sys.stdout.write("mrz " + data.decode("ascii") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
