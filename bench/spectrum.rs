// SPDX-License-Identifier: GPL-3.0-or-later
// Same periodic Hann and coherent gain as QuartzLab, with the upstream
// spectrum display primitives applied to RustFFT output.
use std::io::{self, Read, Write};
use monas_spectrum::frame::{magnitudes_dbfs, fftshift_into};
use rustfft::{FftPlanner, num_complex::Complex};
fn main() -> io::Result<()> {
    let n = std::env::args().nth(1).unwrap().parse::<usize>().unwrap();
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let mut output=io::BufWriter::new(io::stdout().lock());
    let fft=FftPlanner::<f32>::new().plan_fft_forward(n);
    assert_eq!(bytes.len()%(n*8),0);
    for row in bytes.chunks_exact(n*8) {
        let mut z:Vec<Complex<f32>>=row.chunks_exact(8).enumerate().map(|(i,p)| {
            let a=f32::from_le_bytes(p[..4].try_into().unwrap());
            let b=f32::from_le_bytes(p[4..].try_into().unwrap());
            let w=1.0-(std::f64::consts::TAU*i as f64/n as f64).cos();
            Complex::new(a,b)*(w as f32)
        }).collect();
        fft.process(&mut z);
        let mut raw=vec![0.;n];
        let mut shifted=vec![0.;n];
        magnitudes_dbfs(&z,&mut raw);
        fftshift_into(&raw,&mut shifted);
        for x in shifted { output.write_all(&x.to_le_bytes())?; }
    }
    output.flush()
}
