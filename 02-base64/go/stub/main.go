// Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace).
package main

import (
	"errors"
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
var errInvalid = errors.New("invalid input")

// decode decodes Base64 (standard alphabet, no padding, no whitespace).
// It returns errInvalid if the text is not valid in this format.
func decode(text []byte) ([]byte, error) {
	// TODO: implement
	return nil, errInvalid
}

// END ALGORITHM

func main() {
	text, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}

	start := time.Now()
	out, err := decode(text)
	elapsed := time.Since(start)

	if err != nil {
		fmt.Println(err)
	} else {
		os.Stdout.Write(out)
	}
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
