# Go without the internet

- Only Go's own library is here. Random numbers come from math/rand.
- An import or a variable that nothing uses is an error, so take it out.
- Read lines with bufio.NewScanner on os.Stdin, turn them into numbers with strconv.Atoi and check the error it gives.
