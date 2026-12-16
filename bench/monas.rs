// SPDX-License-Identifier: GPL-3.0-or-later
// Build as an example in the exact monas-dsp checkout. Only numerical DSP.
use monas_dsp::correlate::DelayedAutocorrelator;
use monas_dsp::estimate::{moose_offset, moose_variance};
use monas_dsp::uncertainty::Uncertain;
use num_complex::Complex;
use std::io::{self, Read, Write, BufWriter};

fn main() -> io::Result<()> {
    if std::env::args().nth(1).as_deref() == Some("--audit") {
        let mut session: Option<Uncertain> = None;
        for line in io::stdin().lines() {
            let line = line?;
            if line == "reset" { session = None; continue; }
            if line != "skip" {
                let v: Vec<f64> = line.split_whitespace().map(|x| x.parse().unwrap()).collect();
                let next = Uncertain::from_sigma(v[0], v[1]);
                session = Some(session.map_or(next, |prev| prev.combine(&next)));
            }
            if let Some(u) = session { println!("{} {}", u.value(), u.sigma()); }
            else { println!("none"); }
        }
        return Ok(());
    }
    // 256 little endian complex float samples after the common nominal mixer.
    const N: usize = 256;
    const RATE: f64 = 8192.0;
    let mut input = io::stdin().lock();
    let mut output = BufWriter::new(io::stdout().lock());
    let mut buf = [0u8; N*8];
    loop {
        if input.read(&mut buf[..1])? == 0 { break; }
        input.read_exact(&mut buf[1..])?;
        let mut r = DelayedAutocorrelator::new(N/2, N/2);
        let mut state = None;
        let mut energy = 0.0;
        for b in buf.chunks_exact(8) {
            let x = Complex::new(f32::from_le_bytes(b[..4].try_into().unwrap()),
                                 f32::from_le_bytes(b[4..].try_into().unwrap()));
            energy += x.norm_sqr() as f64;
            state = r.push(x);
        }
        let p = state.unwrap().p;
        let hz = moose_offset(p, N/2) * RATE;
        let power = p.norm() / (N/2) as f64;
        let snr = power / (energy / N as f64 - power).max(1e-16);
        let sigma = moose_variance(snr, N/2, N/2).sqrt() * RATE;
        output.write_all(&hz.to_le_bytes())?;
        output.write_all(&sigma.to_le_bytes())?;
    }
    output.flush()
}
