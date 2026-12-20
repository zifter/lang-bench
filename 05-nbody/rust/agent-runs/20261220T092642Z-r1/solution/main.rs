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

const N_BODIES: usize = 5;
const N_PAIRS: usize = N_BODIES * (N_BODIES - 1) / 2;
const DT: f64 = 0.01;

#[derive(Clone, Copy)]
struct Body {
    pos: [f64; 3],
    vel: [f64; 3],
    mass: f64,
}

/// Index pairs (i, j) with i < j, built at compile time so the pair loop has a fixed trip count.
const PAIRS: [(usize, usize); N_PAIRS] = {
    let mut pairs = [(0, 0); N_PAIRS];
    let mut k = 0;
    let mut i = 0;
    while i < N_BODIES {
        let mut j = i + 1;
        while j < N_BODIES {
            pairs[k] = (i, j);
            k += 1;
            j += 1;
        }
        i += 1;
    }
    pairs
};

fn initial_bodies() -> [Body; N_BODIES] {
    let mut bodies = [Body { pos: [0.0; 3], vel: [0.0; 3], mass: SOLAR_MASS }; N_BODIES];
    for (body, p) in bodies[1..].iter_mut().zip(&PLANETS) {
        *body = Body {
            pos: [p[0], p[1], p[2]],
            vel: [p[3] * DAYS_PER_YEAR, p[4] * DAYS_PER_YEAR, p[5] * DAYS_PER_YEAR],
            mass: p[6] * SOLAR_MASS,
        };
    }
    bodies
}

/// Give the Sun the velocity that makes the system's total momentum zero.
fn offset_momentum(bodies: &mut [Body; N_BODIES]) {
    let mut momentum = [0.0; 3];
    for b in bodies.iter() {
        for k in 0..3 {
            momentum[k] += b.vel[k] * b.mass;
        }
    }
    let sun = &mut bodies[0];
    for k in 0..3 {
        sun.vel[k] = -momentum[k] / SOLAR_MASS;
    }
}

fn energy(bodies: &[Body; N_BODIES]) -> f64 {
    let mut e = 0.0;
    for (i, b) in bodies.iter().enumerate() {
        let v2: f64 = b.vel.iter().map(|v| v * v).sum();
        e += 0.5 * b.mass * v2;
        for other in &bodies[i + 1..] {
            let d2: f64 = (0..3).map(|k| (b.pos[k] - other.pos[k]).powi(2)).sum();
            e -= b.mass * other.mass / d2.sqrt();
        }
    }
    e
}

/// One symplectic Euler step: update all velocities from pairwise gravity, then all positions.
fn advance(bodies: &mut [Body; N_BODIES]) {
    for &(i, j) in &PAIRS {
        let d = [
            bodies[i].pos[0] - bodies[j].pos[0],
            bodies[i].pos[1] - bodies[j].pos[1],
            bodies[i].pos[2] - bodies[j].pos[2],
        ];
        let d2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
        let mag = DT / (d2 * d2.sqrt());
        let mi = bodies[i].mass * mag;
        let mj = bodies[j].mass * mag;
        for k in 0..3 {
            bodies[i].vel[k] -= d[k] * mj;
            bodies[j].vel[k] += d[k] * mi;
        }
    }
    for b in bodies.iter_mut() {
        for k in 0..3 {
            b.pos[k] += DT * b.vel[k];
        }
    }
}

/// Set up the system, offset the Sun's momentum, and return the energy before and after `steps` steps of dt = 0.01.
fn simulate(steps: u64) -> (f64, f64) {
    let mut bodies = initial_bodies();
    offset_momentum(&mut bodies);
    let before = energy(&bodies);
    for _ in 0..steps {
        advance(&mut bodies);
    }
    (before, energy(&bodies))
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
