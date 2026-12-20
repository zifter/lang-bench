// N-body: simulate the Jovian planets around the Sun with a symplectic integrator.
package main

import (
	"fmt"
	"math"
	"os"
	"strconv"
	"strings"
	"time"
)

// BEGIN ALGORITHM
// Initial conditions (Benchmarks Game): x, y, z in AU; vx, vy, vz in AU/day (multiply by daysPerYear);
// mass in solar masses (multiply by solarMass). The Sun is at rest at the origin with mass 1.
const (
	solarMass   = 4 * math.Pi * math.Pi
	daysPerYear = 365.24
)

var planets = [4][7]float64{
	{4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01, 1.66007664274403694e-03, 7.69901118419740425e-03, -6.90460016972063023e-05, 9.54791938424326609e-04}, // Jupiter
	{8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01, -2.76742510726862411e-03, 4.99852801234917238e-03, 2.30417297573763929e-05, 2.85885980666130812e-04}, // Saturn
	{1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01, 2.96460137564761618e-03, 2.37847173959480950e-03, -2.96589568540237556e-05, 4.36624404335156298e-05}, // Uranus
	{1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01, 2.68067772490389322e-03, 1.62824170038242295e-03, -9.51592254519715870e-05, 5.15138902046611451e-05}, // Neptune
}

// simulate sets up the system, offsets the Sun's momentum, and returns the energy before and after
// steps steps of dt = 0.01.
func simulate(steps int) (before, after float64) {
	sys := newSystem()
	before = sys.energy()
	for i := 0; i < steps; i++ {
		sys.advance(0.01)
	}
	return before, sys.energy()
}

const (
	numBodies = 5
	numPairs  = numBodies * (numBodies - 1) / 2
)

type vec3 struct{ x, y, z float64 }

// system stores bodies as fixed-size arrays so the hot loop works on contiguous memory
// with constant bounds the compiler can check away.
type system struct {
	pos  [numBodies]vec3
	vel  [numBodies]vec3
	mass [numBodies]float64
}

// newSystem builds the Sun plus the four planets and offsets the Sun's momentum so the
// total momentum of the system is zero.
func newSystem() *system {
	s := &system{}
	s.mass[0] = solarMass
	for i, p := range planets {
		b := i + 1
		s.pos[b] = vec3{p[0], p[1], p[2]}
		s.vel[b] = vec3{p[3] * daysPerYear, p[4] * daysPerYear, p[5] * daysPerYear}
		s.mass[b] = p[6] * solarMass
	}

	var px, py, pz float64
	for i := range s.vel {
		px += s.vel[i].x * s.mass[i]
		py += s.vel[i].y * s.mass[i]
		pz += s.vel[i].z * s.mass[i]
	}
	s.vel[0] = vec3{-px / solarMass, -py / solarMass, -pz / solarMass}
	return s
}

// advance performs one leapfrog step: update velocities from pairwise gravity, then positions.
func (s *system) advance(dt float64) {
	var d [numPairs]vec3
	var mag [numPairs]float64

	k := 0
	for i := 0; i < numBodies; i++ {
		for j := i + 1; j < numBodies; j++ {
			dx := s.pos[i].x - s.pos[j].x
			dy := s.pos[i].y - s.pos[j].y
			dz := s.pos[i].z - s.pos[j].z
			d[k] = vec3{dx, dy, dz}
			d2 := dx*dx + dy*dy + dz*dz
			mag[k] = dt / (d2 * math.Sqrt(d2))
			k++
		}
	}

	k = 0
	for i := 0; i < numBodies; i++ {
		vi := s.vel[i]
		mi := s.mass[i]
		for j := i + 1; j < numBodies; j++ {
			dk, m := d[k], mag[k]
			mjm := s.mass[j] * m
			vi.x -= dk.x * mjm
			vi.y -= dk.y * mjm
			vi.z -= dk.z * mjm
			mim := mi * m
			s.vel[j].x += dk.x * mim
			s.vel[j].y += dk.y * mim
			s.vel[j].z += dk.z * mim
			k++
		}
		s.vel[i] = vi
	}

	for i := range s.pos {
		s.pos[i].x += dt * s.vel[i].x
		s.pos[i].y += dt * s.vel[i].y
		s.pos[i].z += dt * s.vel[i].z
	}
}

// energy returns the total kinetic plus potential energy of the system.
func (s *system) energy() float64 {
	var e float64
	for i := 0; i < numBodies; i++ {
		v := s.vel[i]
		e += 0.5 * s.mass[i] * (v.x*v.x + v.y*v.y + v.z*v.z)
		for j := i + 1; j < numBodies; j++ {
			dx := s.pos[i].x - s.pos[j].x
			dy := s.pos[i].y - s.pos[j].y
			dz := s.pos[i].z - s.pos[j].z
			e -= s.mass[i] * s.mass[j] / math.Sqrt(dx*dx+dy*dy+dz*dz)
		}
	}
	return e
}

// END ALGORITHM

func main() {
	data, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	steps, err := strconv.Atoi(strings.TrimSpace(string(data)))
	if err != nil {
		panic(err)
	}

	start := time.Now()
	before, after := simulate(steps)
	elapsed := time.Since(start)

	fmt.Printf("%.9f\n%.9f\n", before, after)
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
