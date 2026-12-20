// Inflate: decompress a raw DEFLATE stream (RFC 1951).
package main

import (
	"errors"
	"fmt"
	"math/bits"
	"os"
	"sync"
	"time"
)

// BEGIN ALGORITHM
var errMalformed = errors.New("invalid input")

// bitReader reads bits least-significant first, as DEFLATE packs them.
type bitReader struct {
	in    []byte
	pos   int
	bits  uint64
	count uint
}

func (r *bitReader) refill() {
	for r.count <= 56 && r.pos < len(r.in) {
		r.bits |= uint64(r.in[r.pos]) << r.count
		r.pos++
		r.count += 8
	}
}

func (r *bitReader) peek(n uint) uint32 {
	if r.count < n {
		r.refill()
	}
	return uint32(r.bits & (1<<n - 1))
}

func (r *bitReader) consume(n uint) error {
	if n > r.count {
		return errMalformed // the stream ended inside a code
	}
	r.bits >>= n
	r.count -= n
	return nil
}

func (r *bitReader) take(n uint) (uint32, error) {
	v := r.peek(n)
	return v, r.consume(n)
}

// alignToByte drops the bits up to the next byte boundary and returns the reader to whole bytes.
func (r *bitReader) alignToByte() error {
	if err := r.consume(r.count % 8); err != nil {
		return err
	}
	r.pos -= int(r.count / 8)
	r.bits, r.count = 0, 0
	return nil
}

func (r *bitReader) bytes(n int) ([]byte, error) {
	if len(r.in)-r.pos < n {
		return nil, errMalformed
	}
	b := r.in[r.pos : r.pos+n]
	r.pos += n
	return b, nil
}

// huffman is a canonical Huffman code as a lookup table indexed by the next `bits` input bits.
// Each entry is symbol<<4 | code length; 0 marks a bit pattern that is no code.
type huffman struct {
	bits  uint
	table []uint16
}

func newHuffman(lengths []uint8) (*huffman, error) {
	var count [16]int
	for _, l := range lengths {
		count[l]++
	}
	count[0] = 0
	h := &huffman{}
	left := 1
	for l := 1; l < 16; l++ {
		left = left*2 - count[l]
		if left < 0 {
			return nil, errMalformed // over-subscribed (RFC 1951 3.2.2)
		}
		if count[l] > 0 {
			h.bits = uint(l)
		}
	}
	var next [16]uint32
	code := uint32(0)
	for l := 1; l < 16; l++ {
		code = (code + uint32(count[l-1])) << 1
		next[l] = code
	}
	h.table = make([]uint16, 1<<h.bits)
	for sym, l := range lengths {
		if l == 0 {
			continue
		}
		rev := bits.Reverse32(next[l]) >> (32 - uint(l))
		next[l]++
		for i := int(rev); i < len(h.table); i += 1 << l {
			h.table[i] = uint16(sym<<4 | int(l))
		}
	}
	return h, nil
}

func (h *huffman) decode(r *bitReader) (int, error) {
	entry := h.table[r.peek(h.bits)]
	if entry == 0 {
		return 0, errMalformed
	}
	return int(entry >> 4), r.consume(uint(entry & 15))
}

var (
	lengthBase  = [29]int{3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258}
	lengthExtra = [29]uint{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0}
	distBase    = [30]int{1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577}
	distExtra   = [30]uint{0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13}
)

func inflateBlock(r *bitReader, out []byte, lit, dist *huffman) ([]byte, error) {
	for {
		sym, err := lit.decode(r)
		if err != nil {
			return out, err
		}
		switch {
		case sym < 256:
			out = append(out, byte(sym))
		case sym == 256:
			return out, nil
		case sym <= 285:
			extra, err := r.take(lengthExtra[sym-257])
			if err != nil {
				return out, err
			}
			length := lengthBase[sym-257] + int(extra)
			dsym, err := dist.decode(r)
			if err != nil || dsym > 29 {
				return out, errMalformed
			}
			extra, err = r.take(distExtra[dsym])
			if err != nil {
				return out, err
			}
			d := distBase[dsym] + int(extra)
			if d > len(out) {
				return out, errMalformed
			}
			from := len(out) - d
			for i := 0; i < length; i++ {
				out = append(out, out[from+i]) // may overlap what it writes
			}
		default:
			return out, errMalformed
		}
	}
}

var clenOrder = [19]int{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15}

func dynamicCodes(r *bitReader) (*huffman, *huffman, error) {
	var head [3]uint32
	for i, n := range []uint{5, 5, 4} {
		v, err := r.take(n)
		if err != nil {
			return nil, nil, err
		}
		head[i] = v
	}
	nlit, ndist, nclen := int(head[0])+257, int(head[1])+1, int(head[2])+4
	var clen [19]uint8
	for _, i := range clenOrder[:nclen] {
		v, err := r.take(3)
		if err != nil {
			return nil, nil, err
		}
		clen[i] = uint8(v)
	}
	clcode, err := newHuffman(clen[:])
	if err != nil {
		return nil, nil, err
	}
	lengths := make([]uint8, 0, nlit+ndist)
	for len(lengths) < nlit+ndist {
		sym, err := clcode.decode(r)
		if err != nil {
			return nil, nil, err
		}
		if sym < 16 {
			lengths = append(lengths, uint8(sym))
			continue
		}
		var value uint8
		var bitsN, base uint = 7, 11
		switch sym {
		case 16:
			if len(lengths) == 0 {
				return nil, nil, errMalformed
			}
			value, bitsN, base = lengths[len(lengths)-1], 2, 3
		case 17:
			bitsN, base = 3, 3
		}
		extra, err := r.take(bitsN)
		if err != nil {
			return nil, nil, err
		}
		repeat := int(base + uint(extra))
		if len(lengths)+repeat > nlit+ndist {
			return nil, nil, errMalformed
		}
		for i := 0; i < repeat; i++ {
			lengths = append(lengths, value)
		}
	}
	lit, err := newHuffman(lengths[:nlit])
	if err != nil {
		return nil, nil, err
	}
	dist, err := newHuffman(lengths[nlit:])
	return lit, dist, err
}

var fixedCodes = sync.OnceValues(func() (*huffman, *huffman) {
	lit := make([]uint8, 288)
	for i := range lit {
		switch {
		case i < 144:
			lit[i] = 8
		case i < 256:
			lit[i] = 9
		case i < 280:
			lit[i] = 7
		default:
			lit[i] = 8
		}
	}
	dist := make([]uint8, 30)
	for i := range dist {
		dist[i] = 5
	}
	l, _ := newHuffman(lit)
	d, _ := newHuffman(dist)
	return l, d
})

// inflate returns the decompressed bytes, or errMalformed if the stream is malformed.
func inflate(stream []byte) ([]byte, error) {
	r := &bitReader{in: stream}
	var out []byte
	for {
		last, err := r.take(1)
		if err != nil {
			return nil, err
		}
		kind, err := r.take(2)
		if err != nil {
			return nil, err
		}
		switch kind {
		case 0:
			if err := r.alignToByte(); err != nil {
				return nil, err
			}
			header, err := r.bytes(4)
			if err != nil {
				return nil, err
			}
			length := int(header[0]) | int(header[1])<<8
			nlength := int(header[2]) | int(header[3])<<8
			if length != ^nlength&0xFFFF {
				return nil, errMalformed
			}
			data, err := r.bytes(length)
			if err != nil {
				return nil, err
			}
			out = append(out, data...)
		case 1:
			lit, dist := fixedCodes()
			if out, err = inflateBlock(r, out, lit, dist); err != nil {
				return nil, err
			}
		case 2:
			lit, dist, err := dynamicCodes(r)
			if err != nil {
				return nil, err
			}
			if out, err = inflateBlock(r, out, lit, dist); err != nil {
				return nil, err
			}
		default:
			return nil, errMalformed
		}
		if last == 1 {
			return out, nil
		}
	}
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
