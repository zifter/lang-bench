//! N-body: simulate the Jovian planets around the Sun with a symplectic integrator.
use std::time::Instant;

// BEGIN ALGORITHM
/// Initial conditions (Benchmarks Game): x, y, z in AU; vx, vy, vz in AU/day (multiply by DAYS_PER_YEAR);
/// mass in solar masses (multiply by SOLAR_MASS). The Sun is at rest at the origin with mass 1.
const SOLAR_MASS: f64 = 4.0 * std::f64::consts::PI * std::f64::consts::PI;
const DAYS_PER_YEAR: f64 = 365.24;
const PLANETS: [[f64; 7]; 4] = [
    [4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01, 1.66007664274403694e-03, 7.69901118419740425e-03, -6.90460016972063023e-05, 9.54791938424326609e-04], // Jupiter
    [8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01, -2.76742510726862411e-03, 4.99852801234917238e-03, 2.30417297573763929e-05, 2.85885980666130812e-04], // Saturn
    [1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01, 2.96460137564761618e-03, 2.37847173959480950e-03, -2.96589568540237556e-05, 4.36624404335156298e-05], // Uranus
    [1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01, 2.68067772490389322e-03, 1.62824170038242295e-03, -9.51592254519715870e-05, 5.15138902046611451e-05], // Neptune
];

/// Set up the system, offset the Sun's momentum, and return the energy before and after `steps` steps of dt = 0.01.
fn simulate(steps: u64) -> (f64, f64) {
    let mut system = System::new();
    let before = system.energy();
    for _ in 0..steps {
        system.advance(0.01);
    }
    (before, system.energy())
}

const N: usize = PLANETS.len() + 1;
const PAIRS: usize = N * (N - 1) / 2;

type Vec3 = [f64; 3];

/// Bodies stored as parallel arrays; index 0 is the Sun.
struct System {
    pos: [Vec3; N],
    vel: [Vec3; N],
    mass: [f64; N],
}

impl System {
    fn new() -> Self {
        let mut pos = [[0.0; 3]; N];
        let mut vel = [[0.0; 3]; N];
        let mut mass = [SOLAR_MASS; N];
        for (i, p) in PLANETS.iter().enumerate() {
            pos[i + 1] = [p[0], p[1], p[2]];
            vel[i + 1] = [p[3] * DAYS_PER_YEAR, p[4] * DAYS_PER_YEAR, p[5] * DAYS_PER_YEAR];
            mass[i + 1] = p[6] * SOLAR_MASS;
        }
        // Offset the Sun's momentum so the total momentum is zero.
        let mut momentum = [0.0; 3];
        for i in 1..N {
            for k in 0..3 {
                momentum[k] += vel[i][k] * mass[i];
            }
        }
        for k in 0..3 {
            vel[0][k] = -momentum[k] / SOLAR_MASS;
        }
        Self { pos, vel, mass }
    }

    fn energy(&self) -> f64 {
        let mut e = 0.0;
        for i in 0..N {
            let v = self.vel[i];
            e += 0.5 * self.mass[i] * dot(v, v);
            for j in i + 1..N {
                let d = sub(self.pos[i], self.pos[j]);
                e -= self.mass[i] * self.mass[j] / dot(d, d).sqrt();
            }
        }
        e
    }

    #[inline]
    fn advance(&mut self, dt: f64) {
        // Compute all pair separations and force magnitudes first (independent work the
        // compiler can schedule and vectorize), then apply them to the velocities.
        let mut d = [[0.0; 3]; PAIRS];
        let mut p = 0;
        for i in 0..N {
            for j in i + 1..N {
                d[p] = sub(self.pos[i], self.pos[j]);
                p += 1;
            }
        }
        let mut mag = [0.0; PAIRS];
        for (m, dp) in mag.iter_mut().zip(&d) {
            let d2 = dot(*dp, *dp);
            *m = dt / (d2 * d2.sqrt());
        }
        let mut p = 0;
        for i in 0..N {
            for j in i + 1..N {
                let mi = self.mass[i] * mag[p];
                let mj = self.mass[j] * mag[p];
                for k in 0..3 {
                    self.vel[i][k] -= d[p][k] * mj;
                    self.vel[j][k] += d[p][k] * mi;
                }
                p += 1;
            }
        }
        for (x, v) in self.pos.iter_mut().zip(&self.vel) {
            for k in 0..3 {
                x[k] += dt * v[k];
            }
        }
    }
}

#[inline]
fn sub(a: Vec3, b: Vec3) -> Vec3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

#[inline]
fn dot(a: Vec3, b: Vec3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
// END ALGORITHM

fn main() {
    let path = std::env::args().nth(1).expect("usage: main INPUT");
    let steps: u64 = std::fs::read_to_string(path).unwrap().trim().parse().unwrap();

    let start = Instant::now();
    let (before, after) = simulate(steps);
    let elapsed = start.elapsed();

    println!("{before:.9}\n{after:.9}");
    eprintln!("time_ns={}", elapsed.as_nanos());
}
