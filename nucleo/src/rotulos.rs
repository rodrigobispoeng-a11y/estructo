//! VE.29 (22/12/2026): os valores do visualizador de esforços num desenho só. O posicionador de rótulos do VTK
//! (`vtkLabelPlacementMapper`) escolhe quais valores cabem na tela sem se sobrepor e, a cada quadro, desenha a imagem de
//! cada um, cria a textura dela e a manda à placa, uma por uma. Aqui fica a mesma escolha (a árvore de rótulos por
//! prioridade de `vtkLabelHierarchy`, a ordem de visita do iterador QUEUE e o teste de sobreposição), que devolve os
//! retângulos das letras, todas de uma textura guardada.
//!
//! Mesmas contas e mesma ordem do VTK 9.5 (Rendering/Label): os valores escolhidos e a posição deles são os mesmos
//! (tests/test_ve29_rotulos_em_bloco.py compara as imagens pixel a pixel).

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// Nós visitados por quadro, no máximo (`MAXIMUM_NODES_QUEUED` do VTK).
const NOS_NA_FILA: usize = 128;
/// Lado dos ladrilhos da tela no teste de sobreposição, em pixels.
const LADRILHO: f32 = 128.0;

struct No {
    centro: [f64; 3],
    lado: f64,
    rotulos: Vec<u32>,
    filhos: usize, // o 1º dos oito, seguidos; 0 = sem filhos (a raiz não é filha de ninguém)
}

#[derive(Clone, Copy)]
struct Letra {
    avanco: i32,
    largura: i32,
    u0: f32,
    u1: f32,
}

#[pyclass]
pub struct RotulosEmBloco {
    pontos: Vec<[f64; 3]>,
    letras: Vec<Letra>,       // de todos os textos, seguidas
    inicio: Vec<usize>,       // a 1ª letra de cada texto (e o total no fim)
    larguras: Vec<i32>,       // pixels de cada texto
    altura: i32,
    v1: f32,
    nos: Vec<No>,
}

fn dist2(a: &[f64; 3], b: &[f64; 3]) -> f64 {
    let mut d = 0.0;
    for i in 0..3 {
        let v = a[i] - b[i];
        d += v * v;
    }
    d
}

/// Um plano do tronco de visão como o `vtkPlanes` guarda: normal para fora e um ponto.
struct Plano {
    n: [f64; 3],
    p: [f64; 3],
}

impl Plano {
    fn valor(&self, x: &[f64; 3]) -> f64 {
        self.n[0] * (x[0] - self.p[0]) + self.n[1] * (x[1] - self.p[1]) + self.n[2] * (x[2] - self.p[2])
    }

    fn corta(&self, a: &[f64; 3], b: &[f64; 3]) -> Option<[f64; 3]> {
        let n = &self.n;
        let d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
        let num = (n[0] * self.p[0] + n[1] * self.p[1] + n[2] * self.p[2]) - (n[0] * a[0] + n[1] * a[1] + n[2] * a[2]);
        let den = n[0] * d[0] + n[1] * d[1] + n[2] * d[2];
        if den.abs() <= num.abs() * 1.0e-06 {
            return None;
        }
        let t = num / den;
        (0.0..=1.0).contains(&t).then(|| [a[0] + t * d[0], a[1] + t * d[1], a[2] + t * d[2]])
    }
}

fn planos_de(v: &[f64]) -> Vec<Plano> {
    v.chunks_exact(4)
        .map(|q| {
            let n = [-q[0], -q[1], -q[2]];
            let mut p = [0.0; 3];
            let k = if n[0] != 0.0 { 0 } else if n[1] != 0.0 { 1 } else { 2 };
            p[k] = q[3] / n[k];
            Plano { n, p }
        })
        .collect()
}

/// `vtkExtractSelectedFrustum::OverallBoundsTest`: a caixa toca o tronco de visão?
fn na_vista(centro: &[f64; 3], meio: f64, planos: &[Plano]) -> bool {
    let b = |k: usize, alto: bool| if alto { centro[k] + meio } else { centro[k] - meio };
    let mut cruza = false;
    for pl in planos {
        let perto = [b(0, pl.n[0] <= 0.0), b(1, pl.n[1] <= 0.0), b(2, pl.n[2] <= 0.0)];
        if pl.valor(&perto) > 0.0 {
            return false;
        }
        let longe = [b(0, pl.n[0] > 0.0), b(1, pl.n[1] > 0.0), b(2, pl.n[2] > 0.0)];
        if pl.valor(&longe) > 0.0 {
            cruza = true;
            break;
        }
    }
    if !cruza {
        return true;
    }
    // recorte de cada face pelos planos: basta uma que sobre
    let (mut poli, mut sai): (Vec<[f64; 3]>, Vec<[f64; 3]>) = (Vec::with_capacity(16), Vec::with_capacity(16));
    for eixo in 0..3 {
        let (i, j) = ((eixo + 1) % 3, (eixo + 2) % 3);
        for lado in [false, true] {
            poli.clear();
            for (ai, aj) in [(false, false), (true, false), (true, true), (false, true)] {
                let mut p = [0.0; 3];
                p[eixo] = b(eixo, lado);
                p[i] = b(i, ai);
                p[j] = b(j, aj);
                poli.push(p);
            }
            for pl in planos {
                sai.clear();
                for k in 0..poli.len() {
                    let (p, q) = (&poli[k], &poli[(k + 1) % poli.len()]);
                    if let Some(x) = pl.corta(p, q) {
                        sai.push(x);
                    }
                    if pl.valor(q) < 0.0 {
                        sai.push(*q);
                    }
                }
                std::mem::swap(&mut poli, &mut sai);
                if poli.is_empty() {
                    break;
                }
            }
            if !poli.is_empty() {
                return true;
            }
        }
    }
    false
}

/// `vtkCoincidentPoints::SpiralPoints`: o ponto `i` da espiral que afasta os rótulos do mesmo ponto.
fn espiral(i: usize) -> (f64, f64) {
    let pi = std::f64::consts::PI;
    let a = 1.0 / (4.0 * pi * pi);
    let d = 2.0 * i as f64 / 3f64.sqrt();
    let mut t = 0.553 * d.powf(0.502);
    for _ in 0..10 {
        let r = (t * t + a * a).sqrt();
        let f = pi * (t * r + a * a * (t + r).ln()) - d;
        t -= f / (2.0 * pi * r);
    }
    (t * (2.0 * pi * t).cos(), t * (2.0 * pi * t).sin())
}

fn montar_arvore(pontos: &mut [[f64; 3]], prioridade: &[i32], alvo: usize, profundidade: u32) -> Vec<No> {
    let (mut menor, mut maior) = ([f64::INFINITY; 3], [f64::NEG_INFINITY; 3]);
    for p in pontos.iter() {
        for k in 0..3 {
            menor[k] = menor[k].min(p[k]);
            maior[k] = maior[k].max(p[k]);
        }
    }
    let mut centro = [0.0; 3];
    let mut lado = -1.0f64;
    for k in 0..3 {
        centro[k] = (menor[k] + maior[k]) / 2.0;
        lado = lado.max((maior[k] - menor[k]).abs());
    }
    let mut nos = vec![No { centro, lado, rotulos: Vec::new(), filhos: 0 }];
    // do maior ao menor valor; no empate, a ordem de entrada
    let mut ordem: Vec<u32> = (0..pontos.len() as u32).collect();
    ordem.sort_by_key(|&i| std::cmp::Reverse(prioridade[i as usize]));
    for &i in &ordem {
        let mut x = pontos[i as usize];
        for k in 0..3 {
            x[k] = (x[k] - centro[k]) / lado + 0.5;
        }
        let (mut no, mut meio) = (0usize, 1.0);
        while nos[no].rotulos.len() >= alvo {
            meio *= 0.5;
            let mut filho = 0;
            for (k, xk) in x.iter_mut().enumerate() {
                if *xk >= meio {
                    filho |= 1 << k;
                    *xk -= meio;
                }
            }
            if nos[no].filhos == 0 {
                nos[no].filhos = nos.len();
                let (c, l2) = (nos[no].centro, nos[no].lado / 2.0);
                for q in 0..8usize {
                    let mut cq = [0.0; 3];
                    for k in 0..3 {
                        cq[k] = c[k] + (if q & (1 << k) != 0 { 0.5 } else { -0.5 }) * l2;
                    }
                    nos.push(No { centro: cq, lado: l2, rotulos: Vec::new(), filhos: 0 });
                }
            }
            no = nos[no].filhos + filho;
        }
        nos[no].rotulos.push(i);
    }
    // rótulos no mesmo ponto: afastados numa espiral, na ordem em que entraram na árvore
    let escala = lado / f64::from(1u32 << profundidade);
    let chave = |p: &[f64; 3]| p.map(|v| (v + 0.0).to_bits());      // (−0 e 0 são o mesmo ponto)
    let mut iguais: std::collections::HashMap<[u64; 3], Vec<u32>> = std::collections::HashMap::with_capacity(ordem.len());
    for &i in &ordem {
        iguais.entry(chave(&pontos[i as usize])).or_default().push(i);
    }
    for grupo in iguais.values().filter(|g| g.len() > 1) {
        for (q, &i) in grupo.iter().enumerate() {
            let (dx, dy) = espiral(q + 1);
            let p = &mut pontos[i as usize];
            // os pontos do VTK são float32, os da espiral também
            p[0] = f64::from((p[0] + f64::from(dx as f32) * escala) as f32);
            p[1] = f64::from((p[1] + f64::from(dy as f32) * escala) as f32);
        }
    }
    nos
}

/// Os retângulos já postos, por ladrilho da tela (`vtkLabelPlacementMapper::Internal`).
struct Ladrilhos {
    nx: i32,
    ny: i32,
    postos: Vec<Vec<[f64; 4]>>,
}

impl Ladrilhos {
    fn novo(w: i32, h: i32) -> Self {
        let (nx, ny) = ((w as f32 / LADRILHO).ceil() as i32, (h as f32 / LADRILHO).ceil() as i32);
        Ladrilhos { nx, ny, postos: vec![Vec::new(); (nx * ny) as usize] }
    }

    fn por(&mut self, r: [f64; 4]) -> bool {
        let q = |v: f64| v as f32 / LADRILHO;
        let (tx0, tx1) = (q(r[0]).floor() as i32, q(r[1]).ceil() as i32);
        let (ty0, ty1) = (q(r[2]).floor() as i32, q(r[3]).ceil() as i32);
        if tx0 > self.nx || tx1 < 0 || ty0 > self.ny || ty1 < 0 {
            return false;
        }
        let (tx0, ty0) = (tx0.max(0), ty0.max(0));
        let (tx1, ty1) = (tx1.min(self.nx - 1), ty1.min(self.ny - 1));
        for tx in tx0..=tx1 {
            for ty in ty0..=ty1 {
                let l = &self.postos[(tx * self.ny + ty) as usize];
                if l.iter().any(|o| r[0] < o[1] && o[0] < r[1] && r[2] < o[3] && o[2] < r[3]) {
                    return false;
                }
            }
        }
        for tx in tx0..=tx1 {
            for ty in ty0..=ty1 {
                self.postos[(tx * self.ny + ty) as usize].push(r);
            }
        }
        true
    }
}

fn copiar<T: pyo3::buffer::Element + Copy>(py: Python<'_>, b: &Bound<'_, PyAny>, nome: &str) -> PyResult<Vec<T>> {
    let b = PyBuffer::<T>::get(b)?;
    if !b.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("{nome}: esperado array contíguo")));
    }
    b.to_vec(py)
}

#[pymethods]
impl RotulosEmBloco {
    /// `pontos` (n × 3, float32) e `prioridade` (n, int32) dos rótulos; `textos` separados por «\n». A textura: as
    /// `letras`, com o avanço e a largura de cada uma em pixels e as posições `u0`/`u1` dela; `altura` da linha, em pixels,
    /// e `v1` o alto dela na textura. `alvo` e `profundidade`: os de `vtkPointSetToLabelHierarchy`.
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        py: Python<'_>,
        pontos: &Bound<'_, PyAny>,
        prioridade: &Bound<'_, PyAny>,
        textos: &str,
        letras: &str,
        medidas: Vec<(i32, i32, f32, f32)>,
        altura: i32,
        v1: f32,
        alvo: usize,
        profundidade: u32,
    ) -> PyResult<Self> {
        let p: Vec<f32> = copiar(py, pontos, "pontos")?;
        let prioridade: Vec<i32> = copiar(py, prioridade, "prioridade")?;
        let n = prioridade.len();
        if n == 0 || p.len() != 3 * n || textos.split('\n').count() != n || letras.len() != medidas.len() {
            return Err(PyValueError::new_err("tamanhos incompatíveis"));
        }
        if alvo == 0 || altura <= 0 || profundidade > 30 || p.iter().any(|v| !v.is_finite()) {
            return Err(PyValueError::new_err("medidas inválidas"));
        }
        let mut tabela = [None; 128];
        for (b, &(avanco, largura, u0, u1)) in letras.bytes().zip(&medidas) {
            *tabela.get_mut(b as usize).ok_or_else(|| PyValueError::new_err("letra fora do ASCII"))? =
                Some(Letra { avanco, largura, u0, u1 });
        }
        let (mut todas, mut inicio, mut larguras) = (Vec::with_capacity(textos.len()), vec![0], Vec::with_capacity(n));
        for t in textos.split('\n') {
            let mut w = 0;
            for b in t.bytes() {
                let l: Letra = tabela
                    .get(b as usize)
                    .copied()
                    .flatten()
                    .ok_or_else(|| PyValueError::new_err("letra fora da textura"))?;
                w += l.avanco;
                todas.push(l);
            }
            inicio.push(todas.len());
            larguras.push(w);
        }
        let mut pontos: Vec<[f64; 3]> =
            p.chunks_exact(3).map(|q| [f64::from(q[0]), f64::from(q[1]), f64::from(q[2])]).collect();
        // com todos na mesma cota o VTK usa outra árvore (quadtree) e outra ordem de visita
        if pontos.iter().all(|q| q[2] == pontos[0][2]) {
            return Err(PyValueError::new_err("rótulos na mesma cota"));
        }
        let nos = montar_arvore(&mut pontos, &prioridade, alvo, profundidade);
        Ok(RotulosEmBloco { pontos, letras: todas, inicio, larguras, altura, v1, nos })
    }

    fn __len__(&self) -> usize {
        self.larguras.len()
    }

    /// Letras de todos os textos: as saídas de `colocar` precisam de 4 pontos para cada uma.
    #[getter]
    fn n_letras(&self) -> usize {
        self.letras.len()
    }

    /// Os rótulos que cabem na tela de `tela` pixels: grava os quatro cantos de cada letra em `xyz` (m × 3, float32,
    /// pixels) e `uv` (m × 2, float32) e devolve quantas letras. `matriz`: do mundo à vista (−1 a 1), por linhas; `olho` e
    /// `normal`: posição da câmera e normal do plano de vista; `planos`: os seis do `GetFrustumPlanes`.
    #[allow(clippy::too_many_arguments)]
    fn colocar(
        &self,
        matriz: [f64; 16],
        olho: [f64; 3],
        normal: [f64; 3],
        planos: [f64; 24],
        tela: (i32, i32),
        xyz: &Bound<'_, PyAny>,
        uv: &Bound<'_, PyAny>,
    ) -> PyResult<usize> {
        let (bx, bu) = (PyBuffer::<f32>::get(xyz)?, PyBuffer::<f32>::get(uv)?);
        let total = self.letras.len();
        for (b, k) in [(&bx, 3), (&bu, 2)] {
            if b.readonly() || !b.is_c_contiguous() || b.item_count() < 4 * k * total {
                return Err(PyValueError::new_err("saídas: esperados arrays graváveis e contíguos, com 4 pontos por letra"));
            }
        }
        if bx.buf_ptr() == bu.buf_ptr() {
            return Err(PyValueError::new_err("saídas: precisam ser arrays à parte"));
        }
        // SAFETY: buffers graváveis e contíguos de `item_count` float32, distintos, vivos durante a chamada; o Python não
        // roda durante a conta (a trava fica com ela)
        let (x, u) = unsafe {
            (
                std::slice::from_raw_parts_mut(bx.buf_ptr() as *mut f32, bx.item_count()),
                std::slice::from_raw_parts_mut(bu.buf_ptr() as *mut f32, bu.item_count()),
            )
        };
        let (w, h) = tela;
        if w <= 0 || h <= 0 || w > 1 << 16 || h > 1 << 16 {
            return Ok(0);
        }
        let planos = planos_de(&planos);
        let mut ladrilhos = Ladrilhos::novo(w, h);
        let mut feitas = 0;
        if !na_vista(&self.nos[0].centro, self.nos[0].lado / 2.0, &planos) {
            return Ok(0);
        }
        let mut fila = std::collections::VecDeque::from([0usize]);
        let mut na_fila = 0;                        // (a raiz entra na conta depois dos filhos dela, como no VTK)
        while let Some(k) = fila.pop_front() {
            let no = &self.nos[k];
            if no.filhos != 0 && na_fila < NOS_NA_FILA {
                let mut filhos: Vec<(f64, usize)> = (no.filhos..no.filhos + 8)
                    .filter(|&c| na_vista(&self.nos[c].centro, self.nos[c].lado / 2.0, &planos))
                    .map(|c| (dist2(&olho, &self.nos[c].centro), c))
                    .collect();
                filhos.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.cmp(&b.1)));
                for (_, c) in filhos {
                    if na_fila >= NOS_NA_FILA {
                        break;
                    }
                    fila.push_back(c);
                    na_fila += 1;
                }
            }
            if k == 0 {
                na_fila += 1;
            }
            for &i in &no.rotulos {
                let i = i as usize;
                let p = &self.pontos[i];
                if (p[0] - olho[0]) * normal[0] + (p[1] - olho[1]) * normal[1] + (p[2] - olho[2]) * normal[2] > 0.0 {
                    continue;                       // atrás da câmera
                }
                let m = |l: usize| matriz[4 * l] * p[0] + matriz[4 * l + 1] * p[1] + matriz[4 * l + 2] * p[2] + matriz[4 * l + 3];
                let q = m(3);
                if q == 0.0 {
                    continue;
                }
                let ox = ((m(0) / q + 1.0) / 2.0 * f64::from(w)) as i32;
                let oy = ((m(1) / q + 1.0) / 2.0 * f64::from(h)) as i32;
                let (lx, ly) = (self.larguras[i] - 1, self.altura - 1);
                if lx <= 0 || ly <= 0 {
                    continue;
                }
                let r = [f64::from(ox), f64::from(ox) + f64::from(lx), f64::from(oy), f64::from(oy) + f64::from(ly)];
                if r[2] > f64::from(h) || r[3] < 0.0 || r[0] > f64::from(w) || r[1] < 0.0 || !ladrilhos.por(r) {
                    continue;
                }
                // o canto do texto um pixel antes da âncora (`vtkTextMapper::UpdateQuad`)
                let (mut a, b0) = (ox - 1, (oy - 1) as f32);
                let b1 = b0 + self.altura as f32;
                for l in &self.letras[self.inicio[i]..self.inicio[i + 1]] {
                    let (a0, a1) = (a as f32, (a + l.largura) as f32);
                    let (px, pu) = (&mut x[12 * feitas..12 * feitas + 12], &mut u[8 * feitas..8 * feitas + 8]);
                    px.copy_from_slice(&[a0, b0, 0.0, a0, b1, 0.0, a1, b1, 0.0, a1, b0, 0.0]);
                    pu.copy_from_slice(&[l.u0, 0.0, l.u0, self.v1, l.u1, self.v1, l.u1, 0.0]);
                    feitas += 1;
                    a += l.avanco;
                }
            }
        }
        Ok(feitas)
    }
}
