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

// Decoding tables are flat []uint32 slices. Each entry packs:
//
//	bits  0..7   number of bits the code occupies (for subtable pointers: the primary table bits)
//	bits  8..11  extra bits that follow the code (for subtable pointers: log2 of the subtable size)
//	bits 12..15  entry kind
//	bits 16..31  value: literal byte, length/distance base, symbol, or subtable offset
//
// Codes longer than the primary table width are resolved through a second-level subtable; the
// subtable entries carry the full code length so a symbol is consumed in a single step.
const (
	litBits  = 11 // primary table width for literal/length codes
	distBits = 8  // primary table width for distance codes
	clenBits = 7  // code-length codes are at most 7 bits long, so no subtables

	kindLit  = 0 << 12 // literal byte, or a plain symbol (code-length alphabet)
	kindLen  = 1 << 12 // length or distance: base value plus extra bits
	kindEOB  = 2 << 12 // end of block
	kindSub  = 3 << 12 // pointer to a subtable
	kindBad  = 4 << 12 // invalid symbol or unused code
	kindMask = 0xF << 12

	maxMatch = 258
	// outSlack is the free space kept at the end of the output buffer so that a match
	// can be copied eight bytes at a time without per-byte bounds handling.
	outSlack = maxMatch + 8
)

var (
	lengthBase  = [29]uint16{3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258}
	lengthExtra = [29]uint8{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0}
	distBase    = [30]uint16{1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577}
	distExtra   = [30]uint8{0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13}
	clenOrder   = [19]uint8{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15}

	// Per-symbol entry templates (everything except the code length).
	litInfo, distInfo, clenInfo = makeInfo()
	fixedLit, fixedDist         = makeFixed()
)

func makeInfo() (lit [288]uint32, dist [32]uint32, clen [19]uint32) {
	for i := 0; i < 256; i++ {
		lit[i] = uint32(i)<<16 | kindLit
	}
	lit[256] = kindEOB
	for i := range lengthBase {
		lit[257+i] = uint32(lengthBase[i])<<16 | kindLen | uint32(lengthExtra[i])<<8
	}
	lit[286], lit[287] = kindBad, kindBad
	for i := range distBase {
		dist[i] = uint32(distBase[i])<<16 | kindLen | uint32(distExtra[i])<<8
	}
	dist[30], dist[31] = kindBad, kindBad
	for i := range clen {
		clen[i] = uint32(i)<<16 | kindLit
	}
	return
}

func makeFixed() (lit, dist []uint32) {
	var lens [288]uint8
	for i := range lens {
		switch {
		case i < 144:
			lens[i] = 8
		case i < 256:
			lens[i] = 9
		case i < 280:
			lens[i] = 7
		default:
			lens[i] = 8
		}
	}
	lit, err := buildTable(nil, lens[:], litInfo[:], litBits)
	if err != nil {
		panic(err)
	}
	var dlens [32]uint8
	for i := range dlens {
		dlens[i] = 5
	}
	dist, err = buildTable(nil, dlens[:], distInfo[:], distBits)
	if err != nil {
		panic(err)
	}
	return lit, dist
}

// reverseBits returns the low n bits of code in reverse order.
func reverseBits(code uint32, n uint8) uint32 {
	var r uint32
	for i := uint8(0); i < n; i++ {
		r = r<<1 | code&1
		code >>= 1
	}
	return r
}

// buildTable builds a canonical Huffman decoding table for the given code lengths, reusing
// dst's storage. It rejects over-subscribed codes; unused slots of incomplete codes decode
// as kindBad.
func buildTable(dst []uint32, lens []uint8, info []uint32, pb uint) ([]uint32, error) {
	var count [16]int
	for _, l := range lens {
		count[l]++
	}
	count[0] = 0
	left := 1
	for l := 1; l < 16; l++ {
		left = left<<1 - count[l]
		if left < 0 {
			return dst, errMalformed
		}
	}
	var next [16]uint32
	code := uint32(0)
	for l := 1; l < 16; l++ {
		code = (code + uint32(count[l-1])) << 1
		next[l] = code
	}

	size := 1 << pb
	if cap(dst) < size {
		dst = make([]uint32, size, 2*size)
	} else {
		dst = dst[:size]
	}
	for i := range dst {
		dst[i] = kindBad
	}

	// Assign codes and find, for each primary slot that needs one, the subtable size.
	var codes [320]uint16
	var subBits [1 << litBits]uint8
	mask := uint32(size - 1)
	for sym, l := range lens {
		if l == 0 {
			continue
		}
		rev := reverseBits(next[l], l)
		next[l]++
		codes[sym] = uint16(rev)
		if uint(l) > pb {
			p := rev & mask
			if s := l - uint8(pb); s > subBits[p] {
				subBits[p] = s
			}
		}
	}
	for p := 0; p < size; p++ {
		if s := subBits[p]; s > 0 {
			dst[p] = uint32(len(dst))<<16 | kindSub | uint32(s)<<8 | uint32(pb)
			for i := 0; i < 1<<s; i++ {
				dst = append(dst, kindBad)
			}
		}
	}

	for sym, l := range lens {
		if l == 0 {
			continue
		}
		rev := uint32(codes[sym])
		e := info[sym] | uint32(l)
		if uint(l) <= pb {
			for i := rev; i < uint32(size); i += 1 << l {
				dst[i] = e
			}
		} else {
			sub := dst[rev&mask]
			off, sl := sub>>16, sub>>8&0xf
			for i := rev >> pb; i < 1<<sl; i += 1 << (uint(l) - pb) {
				dst[off+i] = e
			}
		}
	}
	return dst, nil
}

func load64(b []byte, i int) uint64 {
	b = b[i : i+8]
	return uint64(b[0]) | uint64(b[1])<<8 | uint64(b[2])<<16 | uint64(b[3])<<24 |
		uint64(b[4])<<32 | uint64(b[5])<<40 | uint64(b[6])<<48 | uint64(b[7])<<56
}

func store64(b []byte, i int, v uint64) {
	b = b[i : i+8]
	b[0], b[1], b[2], b[3] = byte(v), byte(v>>8), byte(v>>16), byte(v>>24)
	b[4], b[5], b[6], b[7] = byte(v>>32), byte(v>>40), byte(v>>48), byte(v>>56)
}

// grow returns a larger copy of out[:op] with at least need bytes free after op.
func grow(out []byte, op, need int) []byte {
	n := 2 * len(out)
	if n < op+need {
		n = op + need
	}
	b := make([]byte, n)
	copy(b, out[:op])
	return b
}

type inflater struct {
	in     []byte
	pos    int    // next input byte not yet in bitbuf
	bitbuf uint64 // pending bits, LSB first; bits above nbits may hold stale copies of in[pos:]
	nbits  uint
	pad    int // zero bytes fed into bitbuf past the end of the input

	out []byte
	op  int // bytes of out written so far

	lit, dist, clen []uint32 // dynamic tables, reused across blocks
}

// refill tops bitbuf up to at least 56 bits. Past the end of input it feeds zero bytes and
// counts them in pad; overrun reports whether any of those were actually consumed.
// Requires nbits < 56.
func (f *inflater) refill() {
	if f.pos+8 <= len(f.in) {
		f.bitbuf |= load64(f.in, f.pos) << f.nbits
		f.pos += int((63 - f.nbits) >> 3)
		f.nbits |= 56
		return
	}
	for f.nbits <= 56 {
		if f.pos < len(f.in) {
			f.bitbuf |= uint64(f.in[f.pos]) << f.nbits
			f.pos++
		} else {
			f.bitbuf &^= 0xff << f.nbits
			f.pad++
		}
		f.nbits += 8
	}
}

func (f *inflater) overrun() bool { return f.pad*8 > int(f.nbits) }

// bits reads n (<= 32) bits.
func (f *inflater) bits(n uint) (uint32, error) {
	if f.nbits < n {
		f.refill()
		if f.overrun() {
			return 0, errMalformed
		}
	}
	v := uint32(f.bitbuf & (1<<n - 1))
	f.bitbuf >>= n
	f.nbits -= n
	return v, nil
}

func (f *inflater) stored() error {
	if f.overrun() {
		return errMalformed
	}
	// Discard the partial byte and hand the whole buffered bytes back to the input.
	f.pos -= int(f.nbits>>3) - f.pad
	f.bitbuf, f.nbits, f.pad = 0, 0, 0

	if len(f.in)-f.pos < 4 {
		return errMalformed
	}
	b := f.in[f.pos : f.pos+4]
	n := int(b[0]) | int(b[1])<<8
	nn := int(b[2]) | int(b[3])<<8
	if n != nn^0xffff {
		return errMalformed
	}
	f.pos += 4
	if len(f.in)-f.pos < n {
		return errMalformed
	}
	if f.op+n+outSlack > len(f.out) {
		f.out = grow(f.out, f.op, n+outSlack)
	}
	f.op += copy(f.out[f.op:], f.in[f.pos:f.pos+n])
	f.pos += n
	return nil
}

// readDynamic reads a dynamic block header and builds f.lit and f.dist.
func (f *inflater) readDynamic() error {
	v, err := f.bits(14)
	if err != nil {
		return err
	}
	nlit := int(v&31) + 257
	ndist := int(v>>5&31) + 1
	nclen := int(v>>10) + 4

	var clens [19]uint8
	for i := 0; i < nclen; i++ {
		v, err := f.bits(3)
		if err != nil {
			return err
		}
		clens[clenOrder[i]] = uint8(v)
	}
	if f.clen, err = buildTable(f.clen, clens[:], clenInfo[:], clenBits); err != nil {
		return err
	}

	var lens [320]uint8
	n := nlit + ndist
	for i := 0; i < n; {
		if f.nbits < 14 { // longest code-length code plus its extra bits
			f.refill()
			if f.overrun() {
				return errMalformed
			}
		}
		e := f.clen[f.bitbuf&(1<<clenBits-1)]
		if e&kindMask != kindLit {
			return errMalformed
		}
		f.bitbuf >>= e & 0xff
		f.nbits -= uint(e & 0xff)

		sym := uint8(e >> 16)
		if sym < 16 {
			lens[i] = sym
			i++
			continue
		}
		var val uint8
		var rep int
		switch sym {
		case 16:
			if i == 0 {
				return errMalformed
			}
			val = lens[i-1]
			rep = 3 + int(f.bitbuf&3)
			f.bitbuf >>= 2
			f.nbits -= 2
		case 17:
			rep = 3 + int(f.bitbuf&7)
			f.bitbuf >>= 3
			f.nbits -= 3
		default:
			rep = 11 + int(f.bitbuf&127)
			f.bitbuf >>= 7
			f.nbits -= 7
		}
		if i+rep > n {
			return errMalformed
		}
		for ; rep > 0; rep-- {
			lens[i] = val
			i++
		}
	}

	if f.lit, err = buildTable(f.lit, lens[:nlit], litInfo[:], litBits); err != nil {
		return err
	}
	f.dist, err = buildTable(f.dist, lens[nlit:n], distInfo[:], distBits)
	return err
}

// huffman decodes one Huffman-coded block. The hot state lives in locals.
func (f *inflater) huffman(lit, dist []uint32) error {
	in := f.in
	pos, bitbuf, nbits := f.pos, f.bitbuf, f.nbits
	out, op := f.out, f.op
	for {
		// 48 bits cover the longest length code, its extra bits, distance code and extra bits.
		if nbits < 48 {
			if pos+8 <= len(in) {
				bitbuf |= load64(in, pos) << nbits
				pos += int((63 - nbits) >> 3)
				nbits |= 56
			} else {
				f.pos, f.bitbuf, f.nbits = pos, bitbuf, nbits
				f.refill()
				if f.overrun() {
					return errMalformed
				}
				pos, bitbuf, nbits = f.pos, f.bitbuf, f.nbits
			}
		}
		if op+outSlack > len(out) {
			out = grow(out, op, outSlack)
		}

		e := lit[bitbuf&(1<<litBits-1)]
		if e&kindMask == kindSub {
			e = lit[e>>16+uint32(bitbuf>>litBits)&(1<<(e>>8&0xf)-1)]
		}
		bitbuf >>= e & 0xff
		nbits -= uint(e & 0xff)

		switch e & kindMask {
		case kindLit:
			out[op] = byte(e >> 16)
			op++
			continue
		case kindLen:
		case kindEOB:
			f.pos, f.bitbuf, f.nbits = pos, bitbuf, nbits
			f.out, f.op = out, op
			return nil
		default:
			return errMalformed
		}

		extra := e >> 8 & 0xf
		length := int(e>>16) + int(bitbuf&(1<<extra-1))
		bitbuf >>= extra
		nbits -= uint(extra)

		e = dist[bitbuf&(1<<distBits-1)]
		if e&kindMask == kindSub {
			e = dist[e>>16+uint32(bitbuf>>distBits)&(1<<(e>>8&0xf)-1)]
		}
		if e&kindMask != kindLen {
			return errMalformed
		}
		bitbuf >>= e & 0xff
		nbits -= uint(e & 0xff)
		extra = e >> 8 & 0xf
		d := int(e>>16) + int(bitbuf&(1<<extra-1))
		bitbuf >>= extra
		nbits -= uint(extra)
		if d > op {
			return errMalformed
		}

		src := op - d
		switch {
		case d >= 8:
			// Each 8-byte load reads only bytes already written; the overshoot past
			// op+length lands in the slack and is overwritten later.
			for i := 0; i < length; i += 8 {
				store64(out, op+i, load64(out, src+i))
			}
		case d == 1:
			b := out[src]
			s := out[op : op+length]
			for i := range s {
				s[i] = b
			}
		default:
			for i := 0; i < length; i++ {
				out[op+i] = out[src+i]
			}
		}
		op += length
	}
}

// inflate returns the decompressed bytes, or errMalformed if the stream is malformed.
func inflate(stream []byte) ([]byte, error) {
	f := inflater{in: stream, out: make([]byte, 4*len(stream)+outSlack+1024)}
	for {
		hdr, err := f.bits(3)
		if err != nil {
			return nil, err
		}
		switch hdr >> 1 {
		case 0:
			err = f.stored()
		case 1:
			err = f.huffman(fixedLit, fixedDist)
		case 2:
			if err = f.readDynamic(); err == nil {
				err = f.huffman(f.lit, f.dist)
			}
		default:
			err = errMalformed
		}
		if err != nil {
			return nil, err
		}
		if hdr&1 != 0 {
			break
		}
	}
	if f.overrun() {
		return nil, errMalformed
	}
	return f.out[:f.op], nil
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
