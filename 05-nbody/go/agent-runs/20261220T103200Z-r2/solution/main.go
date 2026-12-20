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

const numBodies = len(planets) + 1

type body struct {
	x, y, z, vx, vy, vz, mass float64
}

type system [numBodies]body

// newSystem builds the Sun plus the four planets and offsets the Sun's momentum so the
// total momentum of the system is zero.
func newSystem() *system {
	var s system
	s[0] = body{mass: solarMass}
	for i, p := range planets {
		s[i+1] = body{
			x: p[0], y: p[1], z: p[2],
			vx: p[3] * daysPerYear, vy: p[4] * daysPerYear, vz: p[5] * daysPerYear,
			mass: p[6] * solarMass,
		}
	}

	var px, py, pz float64
	for i := range s {
		b := &s[i]
		px += b.vx * b.mass
		py += b.vy * b.mass
		pz += b.vz * b.mass
	}
	s[0].vx = -px / solarMass
	s[0].vy = -py / solarMass
	s[0].vz = -pz / solarMass
	return &s
}

// energy returns the total (kinetic plus potential) energy of the system.
func (s *system) energy() float64 {
	var e float64
	for i := range s {
		bi := &s[i]
		e += 0.5 * bi.mass * (bi.vx*bi.vx + bi.vy*bi.vy + bi.vz*bi.vz)
		for j := i + 1; j < numBodies; j++ {
			bj := &s[j]
			dx := bi.x - bj.x
			dy := bi.y - bj.y
			dz := bi.z - bj.z
			e -= bi.mass * bj.mass / math.Sqrt(dx*dx+dy*dy+dz*dz)
		}
	}
	return e
}

// advance performs one symplectic Euler step of size dt: update velocities from pairwise
// gravitational interactions, then move every body.
func (s *system) advance(dt float64) {
	for i := 0; i < numBodies; i++ {
		bi := &s[i]
		for j := i + 1; j < numBodies; j++ {
			bj := &s[j]
			dx := bi.x - bj.x
			dy := bi.y - bj.y
			dz := bi.z - bj.z
			d2 := dx*dx + dy*dy + dz*dz
			mag := dt / (d2 * math.Sqrt(d2))
			mi := bi.mass * mag
			mj := bj.mass * mag
			bi.vx -= dx * mj
			bi.vy -= dy * mj
			bi.vz -= dz * mj
			bj.vx += dx * mi
			bj.vy += dy * mi
			bj.vz += dz * mi
		}
	}
	for i := range s {
		b := &s[i]
		b.x += dt * b.vx
		b.y += dt * b.vy
		b.z += dt * b.vz
	}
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
