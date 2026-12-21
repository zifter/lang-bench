// Inflate: decompress a raw DEFLATE stream (RFC 1951).
package main

import (
	"errors"
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
var errMalformed = errors.New("invalid input")

// inflate returns the decompressed bytes, or errMalformed if the stream is malformed.
func inflate(stream []byte) ([]byte, error) {
	// TODO: implement
	return nil, errMalformed
}

// END ALGORITHM

func main() {
	stream, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}

	start := time.Now()
	out, err := inflate(stream)
	elapsed := time.Since(start)

	if err != nil {
		fmt.Println(err)
	} else {
		os.Stdout.Write(out)
	}
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
