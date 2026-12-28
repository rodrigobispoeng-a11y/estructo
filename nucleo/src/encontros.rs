//! IU.F163 (22/12/2026, frente do modelador): o recorte da edição da vista 3D (`encontros.recortar_encontros` com
//! `somente`) contado aqui, sem a trava do Python (GIL).
//!
//! Na tela, o recorte do comando roda numa linha de fundo e cedia a vez à planta (`prioridade.ceder`) a cada elemento:
//! o 3D só ficava em dia centenas de ms depois do comando, com 10–40 ms de conta. Aqui a conta inteira roda solta da
//! trava (as outras linhas do Python, a tela inclusive, andam em paralelo) e não precisa ceder.
//!
//! Cada passo repete, na mesma ordem, a referência em Python de `estructo/geometria/encontros.py`, que continua no lugar
//! e é a resposta oficial: `_vizinhanca_da_edicao`, `fechar_cantos` (`_cantos_do_grupo`, `_pontas`, `_esticar`,
//! `_alcance_da_ponta`), o laço de `_recortar_encontros` (`ganha`, `ganha_em_parte`, `recortar`, `_sob_e_sobre`),
//! `_aparar_estacas` e `marcar_emendas`. Os polígonos saem do mesmo Clipper do pyclipper (`clipper.rs`). O recorte em
//! 3D da escada e da viga alavanca (`_recortar_em_3d`, malhas inclinadas) fica no Python: o núcleo devolve para cada
//! peça dessas os cortadores que a tocam, e as emendas desses elementos também são marcadas lá, depois do corte.
//!
//! Onde a referência levantaria exceção (polígono que o Clipper recusa, contorno vazio) ou num caso fora do que o
//! núcleo cobre (dois prismas com o mesmo ID), a função devolve `None` e o Python faz a conta (e levanta, se for o
//! caso). Prova: tools/bench/recorte_nucleo_igual.py (o mesmo resultado do Python, prisma a prisma, em 11 obras).

use crate::clipper::{self, Caminho};
use crate::{ponto_no_poligono_cru, py_hypot, DENTRO, FORA};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFrozenSet, PyList, PySet, PyString, PyTuple};
use std::cmp::Ordering;
use std::collections::{HashMap, HashSet};
use std::sync::{Arc, Mutex};

type Pt = (f64, f64);

const ESCALA: f64 = 1_000_000.0; // encontros.ESCALA (m → µm)
const TOL_Z: f64 = 1e-6;
const TOL_PONTA: f64 = 1e-4;
const AREA_MINIMA: f64 = 1e-8;
const CELULA: f64 = 2.0;
const CELULA_Z: f64 = 1.0;
const FOLGA_CAIXA: f64 = 1e-5; // encontros._FOLGA_CAIXA
const GRADE_LADOS: f64 = 0.5; // m: células da triagem dos lados nas emendas (só desempenho)

/// Espalhamento rápido para chaves inteiras (o de FxHash, do rustc): o SipHash padrão pesava na vizinhança.
#[derive(Default, Clone, Copy)]
struct Fx(u64);

impl std::hash::Hasher for Fx {
    fn finish(&self) -> u64 {
        self.0
    }
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.write_u64(b as u64);
        }
    }
    fn write_u64(&mut self, i: u64) {
        self.0 = (self.0.rotate_left(5) ^ i).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
    }
    fn write_u32(&mut self, i: u32) {
        self.write_u64(i as u64)
    }
    fn write_i64(&mut self, i: i64) {
        self.write_u64(i as u64)
    }
    fn write_usize(&mut self, i: usize) {
        self.write_u64(i as u64)
    }
}

type FxMapa<K, V> = HashMap<K, V, std::hash::BuildHasherDefault<Fx>>;
type FxConj<K> = HashSet<K, std::hash::BuildHasherDefault<Fx>>;

/// Números dos textos de elemento e pavimento (comparar e espalhar inteiros na vizinhança, não textos).
static NOMES: Mutex<Option<HashMap<String, u32>>> = Mutex::new(None);

fn numero(nomes: &mut HashMap<String, u32>, s: &str) -> u32 {
    if let Some(&n) = nomes.get(s) {
        return n;
    }
    let n = nomes.len() as u32;
    nomes.insert(s.to_owned(), n);
    n
}

/// Recusa: a referência em Python faz a conta (`None` no Python).
struct Recusa;

impl From<clipper::Erro> for Recusa {
    fn from(_: clipper::Erro) -> Self {
        Recusa
    }
}

// ------------------------------------------------------------------------------------------------- aritmética do Python

/// `sum(...)` de floats do CPython 3.12+ (começa no inteiro 0; Neumaier, `builtin_sum_impl`). Vazia: 0.
pub(crate) fn soma_py<I: Iterator<Item = f64>>(mut it: I) -> f64 {
    let Some(primeiro) = it.next() else { return 0.0 };
    let mut f = 0.0 + primeiro; // `0 + x`: o int 0 vira 0.0 (0 + -0.0 = 0.0)
    let mut c = 0.0f64;
    for x in it {
        let t = f + x;
        if f.abs() >= x.abs() {
            c += (f - t) + x;
        } else {
            c += (x - t) + f;
        }
        f = t;
    }
    if c != 0.0 && c.is_finite() {
        f += c;
    }
    f
}

/// `round(x, n)` do Python (dtoa correta, empate para o par; a formatação do Rust é exata e faz o mesmo).
pub(crate) fn arredondar(x: f64, n: usize) -> f64 {
    if !x.is_finite() {
        return x;
    }
    format!("{:.*}", n, x).parse().unwrap_or(x)
}

/// `a < b` de dois floats do Python como comparação total para ordenar (sem NaN aqui).
fn cmp_f(a: f64, b: f64) -> Ordering {
    a.partial_cmp(&b).unwrap_or(Ordering::Equal)
}

fn cmp_pt(a: &Pt, b: &Pt) -> Ordering {
    cmp_f(a.0, b.0).then_with(|| cmp_f(a.1, b.1))
}

/// `pg.area_assinada`
fn area_assinada(p: &[Pt]) -> f64 {
    let n = p.len();
    if n < 3 {
        return 0.0;
    }
    let mut soma = 0.0;
    for i in 0..n {
        let (x1, y1) = p[i];
        let (x2, y2) = p[(i + 1) % n];
        soma += x1 * y2 - x2 * y1;
    }
    soma / 2.0
}

fn area(p: &[Pt]) -> f64 {
    area_assinada(p).abs()
}

/// `math.dist(a, b)` (CPython: `vector_norm` das diferenças, como `math.hypot`).
fn dist(a: Pt, b: Pt) -> f64 {
    py_hypot(a.0 - b.0, a.1 - b.1)
}

/// `solidos._anti_horario`
fn anti_horario(p: Vec<Pt>) -> Vec<Pt> {
    if area_assinada(&p) >= 0.0 {
        p
    } else {
        p.into_iter().rev().collect()
    }
}

/// `encontros._int`: `round(x * ESCALA)` (empate para o par).
fn inteiro(p: &[Pt]) -> Caminho {
    p.iter().map(|&(x, y)| ((x * ESCALA).round_ties_even() as i64, (y * ESCALA).round_ties_even() as i64)).collect()
}

/// `encontros._real`
fn real(c: &[(i64, i64)]) -> Vec<Pt> {
    c.iter().map(|&(x, y)| (x as f64 / ESCALA, y as f64 / ESCALA)).collect()
}

type Caixa = (f64, f64, f64, f64);

/// `encontros._caixa_contorno` (`min`/`max` do Python: troca só se for estritamente menor/maior).
fn caixa(c: &[Pt]) -> Result<Caixa, Recusa> {
    let Some(&(x, y)) = c.first() else { return Err(Recusa) };
    let (mut x0, mut y0, mut x1, mut y1) = (x, y, x, y);
    for &(x, y) in &c[1..] {
        if x < x0 {
            x0 = x;
        }
        if y < y0 {
            y0 = y;
        }
        if x > x1 {
            x1 = x;
        }
        if y > y1 {
            y1 = y;
        }
    }
    Ok((x0, y0, x1, y1))
}

fn tocam(a: &Caixa, b: &Caixa) -> bool {
    a.0 < b.2 && b.0 < a.2 && a.1 < b.3 && b.1 < a.3
}

// ------------------------------------------------------------------------------------------------------------ prismas

/// O que o recorte lê de um `solidos.Prisma`, lido uma vez por prisma (guardado no próprio prisma).
pub struct Pr {
    id: String,
    elemento: String,
    num_elemento: u32,
    num_pavimento: u32,
    tipo: String,
    pavimento: String,
    ocorrencia: i64,
    contorno: Arc<Vec<Pt>>,
    furos: Arc<Vec<Vec<Pt>>>,
    z0: f64,
    z1: f64,
    nome: String,
    malha: bool, // `getattr(p, "vertices", ())` não vazio
}

/// O que a vizinhança lê de cada prisma, contíguo (24 mil prismas na OBRA-7: varrer isto custa ~0,1 ms).
#[derive(Clone, Copy)]
struct Resumo {
    num_elemento: u32,
    num_pavimento: u32,
    viga: bool,
    corta: bool, // tipo em TIPOS_QUE_CORTAM
    ocorrencia: i64,
    z0: f64,
    z1: f64,
}

impl Resumo {
    fn de(p: &Pr) -> Resumo {
        Resumo {
            num_elemento: p.num_elemento,
            num_pavimento: p.num_pavimento,
            viga: p.tipo == "Viga",
            corta: TIPOS_QUE_CORTAM.contains(&p.tipo.as_str()),
            ocorrencia: p.ocorrencia,
            z0: p.z0,
            z1: p.z1,
        }
    }
}

/// Prismas já lidos, pelo endereço do objeto do Python (o objeto fica guardado junto: o endereço não é reaproveitado
/// enquanto a entrada existe), e a lista da última chamada (endereços e resumos, na ordem): a Cena3D passa o mesmo
/// edifício a cada comando, com só os elementos editados trocados, e a leitura vira uma comparação em sequência.
struct Lidos {
    mapa: FxMapa<usize, (Py<PyAny>, Arc<Pr>)>,
    enderecos: Vec<usize>,
    resumos: Vec<Resumo>,
}

static LIDOS: Mutex<Option<Lidos>> = Mutex::new(None);

fn pares(obj: &Bound<'_, PyAny>) -> PyResult<Vec<Pt>> {
    crate::pares2(obj)
}

fn ler_prisma(p: &Bound<'_, PyAny>) -> PyResult<Arc<Pr>> {
    let py = p.py();
    let mut furos = Vec::new();
    for f in p.getattr(pyo3::intern!(py, "furos"))?.try_iter()? {
        furos.push(pares(&f?)?);
    }
    let malha = match p.getattr(pyo3::intern!(py, "vertices")) {
        Ok(v) => v.is_truthy()?,
        Err(_) => false,
    };
    let elemento: String = p.getattr(pyo3::intern!(py, "elemento_id"))?.extract()?;
    let pavimento: String = p.getattr(pyo3::intern!(py, "pavimento_id"))?.extract()?;
    let (num_elemento, num_pavimento) = {
        let mut g = NOMES.lock().unwrap_or_else(|e| e.into_inner());
        let nomes = g.get_or_insert_with(HashMap::new);
        (numero(nomes, &elemento), numero(nomes, &pavimento))
    };
    let pr = Arc::new(Pr {
        id: p.getattr(pyo3::intern!(py, "id"))?.extract()?,
        elemento,
        num_elemento,
        num_pavimento,
        tipo: p.getattr(pyo3::intern!(py, "tipo"))?.extract()?,
        pavimento,
        ocorrencia: p.getattr(pyo3::intern!(py, "ocorrencia"))?.extract()?,
        contorno: Arc::new(pares(&p.getattr(pyo3::intern!(py, "contorno"))?)?),
        furos: Arc::new(furos),
        z0: p.getattr(pyo3::intern!(py, "z0"))?.extract()?,
        z1: p.getattr(pyo3::intern!(py, "z1"))?.extract()?,
        nome: p.getattr(pyo3::intern!(py, "nome"))?.extract()?,
        malha,
    });
    Ok(pr)
}

/// Os resumos de todos os prismas, na ordem, e o acesso ao prisma inteiro pelo índice (`Lidos.mapa`, já com os que
/// faltavam). Erro se algum prisma não se deixa ler.
fn ler_prismas<'py>(prismas: &Bound<'py, PyTuple>) -> PyResult<(Vec<usize>, Vec<Resumo>)> {
    let itens = prismas.as_slice();
    let enderecos: Vec<usize> = itens.iter().map(|o| o.as_ptr() as usize).collect();
    let mut resumos: Vec<Resumo> = Vec::with_capacity(itens.len());
    let mut faltam: Vec<usize> = Vec::new();
    {
        let guarda = LIDOS.lock().unwrap_or_else(|e| e.into_inner());
        let vazio = (FxMapa::default(), Vec::new(), Vec::new());
        let (mapa, ant_end, ant_res) = match guarda.as_ref() {
            Some(l) => (&l.mapa, &l.enderecos, &l.resumos),
            None => (&vazio.0, &vazio.1, &vazio.2),
        };
        let mut posicao: Option<FxMapa<usize, usize>> = None; // endereço → índice na chamada anterior (só se preciso)
        let mut j = 0usize;
        let mut quebrou = false;
        for (i, &e) in enderecos.iter().enumerate() {
            if j < ant_end.len() && ant_end[j] == e {
                resumos.push(ant_res[j]);
                j += 1;
                quebrou = false;
                continue;
            }
            match mapa.get(&e) {
                Some((_, pr)) => {
                    resumos.push(Resumo::de(pr));
                    if !quebrou {
                        // fora de sequência: acha onde este estava na anterior e segue dali
                        let pos = posicao.get_or_insert_with(|| ant_end.iter().enumerate().map(|(k, &x)| (x, k)).collect());
                        if let Some(&k) = pos.get(&e) {
                            j = k + 1;
                        }
                    }
                }
                None => {
                    resumos.push(Resumo { num_elemento: 0, num_pavimento: 0, viga: false, corta: false, ocorrencia: 0,
                                          z0: 0.0, z1: 0.0 });
                    faltam.push(i);
                    quebrou = true;
                }
            }
        }
    }
    // sem a trava do núcleo: ler um prisma chama o Python
    let mut novos = Vec::with_capacity(faltam.len());
    for i in faltam {
        let pr = ler_prisma(&itens[i])?;
        resumos[i] = Resumo::de(&pr);
        novos.push((i, pr));
    }
    let mut velhos = None;
    {
        let mut guarda = LIDOS.lock().unwrap_or_else(|e| e.into_inner());
        let l = guarda.get_or_insert_with(|| Lidos { mapa: FxMapa::default(), enderecos: Vec::new(), resumos: Vec::new() });
        for (i, pr) in novos {
            l.mapa.insert(enderecos[i], (itens[i].clone().unbind(), pr));
        }
        if l.mapa.len() > 2 * itens.len() + 4096 {
            // fica só o desta chamada; o resto sai (os objetos do Python são soltos fora da trava do núcleo)
            let mut ficam = FxMapa::default();
            for &e in &enderecos {
                if let Some(v) = l.mapa.remove(&e) {
                    ficam.insert(e, v);
                }
            }
            velhos = Some(std::mem::replace(&mut l.mapa, ficam));
        }
        l.enderecos = enderecos.clone();
        l.resumos = resumos.clone();
    }
    drop(velhos);
    Ok((enderecos, resumos))
}

/// Os prismas inteiros dos índices pedidos (lidos antes por `ler_prismas`).
fn prismas_de(enderecos: &[usize], indices: &[usize]) -> Option<Vec<Arc<Pr>>> {
    let guarda = LIDOS.lock().unwrap_or_else(|e| e.into_inner());
    let mapa = &guarda.as_ref()?.mapa;
    indices.iter().map(|&i| mapa.get(&enderecos[i]).map(|(_, pr)| pr.clone())).collect()
}

/// Prisma durante a conta: o de origem (índice na entrada) com o que já mudou.
#[derive(Clone)]
struct Q {
    o: usize,
    b: Arc<Pr>,
    id: String,
    contorno: Arc<Vec<Pt>>,
    furos: Arc<Vec<Vec<Pt>>>,
    z0: f64,
    z1: f64,
    emendas: Option<Vec<(usize, usize, u8)>>, // (anel, lado, 0 = "z0" | 1 = "z1")
    perto3d: Option<Vec<usize>>,               // cortadores 3D (índices em `todos`), para o Python
}

impl Q {
    fn de(o: usize, b: &Arc<Pr>) -> Q {
        Q {
            o,
            b: b.clone(),
            id: b.id.clone(),
            contorno: b.contorno.clone(),
            furos: b.furos.clone(),
            z0: b.z0,
            z1: b.z1,
            emendas: None,
            perto3d: None,
        }
    }
    fn tipo(&self) -> &str {
        &self.b.tipo
    }
}

fn prioridade(tipo: &str) -> i32 {
    match tipo {
        "Pilar" => 0,
        "Viga" => 1,
        "Laje" => 2,
        _ => 9,
    }
}

const TIPOS_TIRANTE: [&str; 5] = ["Tirante", "BulboTirante", "PerfuracaoTirante", "BainhaTirante", "CabecaTirante"];

/// `encontros._ordem`: (nome, vértices arredondados em ordem, z0, z1, id).
fn cmp_ordem(a: &Q, b: &Q) -> Ordering {
    fn chave(p: &Q) -> Vec<Pt> {
        let mut v: Vec<Pt> = p.contorno.iter().map(|&(x, y)| (arredondar(x, 6), arredondar(y, 6))).collect();
        v.sort_by(cmp_pt);
        v
    }
    a.b.nome
        .cmp(&b.b.nome)
        .then_with(|| {
            let (ca, cb) = (chave(a), chave(b));
            for (x, y) in ca.iter().zip(cb.iter()) {
                let o = cmp_pt(x, y);
                if o != Ordering::Equal {
                    return o;
                }
            }
            ca.len().cmp(&cb.len())
        })
        .then_with(|| cmp_f(arredondar(a.z0, 6), arredondar(b.z0, 6)))
        .then_with(|| cmp_f(arredondar(a.z1, 6), arredondar(b.z1, 6)))
        .then_with(|| a.id.cmp(&b.id))
}

/// `encontros.ganha`
fn ganha(q: &Q, p: &Q) -> bool {
    if q.b.elemento == p.b.elemento || q.tipo() == "Volumetria" || p.tipo() == "Volumetria" || q.tipo() == "Muro"
        || p.tipo() == "Muro" || q.tipo() == "Fechamento" || p.tipo() == "Fechamento"
    {
        return false;
    }
    if TIPOS_TIRANTE.contains(&q.tipo()) || TIPOS_TIRANTE.contains(&p.tipo()) {
        return false;
    }
    if !(q.z0 <= p.z0 + TOL_Z && q.z1 >= p.z1 - TOL_Z) {
        return false;
    }
    let (pq, pp) = (prioridade(q.tipo()), prioridade(p.tipo()));
    if pq != pp {
        return pq < pp;
    }
    if p.tipo() != "Viga" {
        return false;
    }
    let mesma_faixa = (q.z0 - p.z0).abs() <= TOL_Z && (q.z1 - p.z1).abs() <= TOL_Z;
    if mesma_faixa {
        cmp_ordem(q, p) == Ordering::Less
    } else {
        true
    }
}

/// `encontros.ganha_em_parte`
fn ganha_em_parte(q: &Q, p: &Q) -> bool {
    if q.tipo() != "Viga" || p.tipo() != "Viga" || q.b.elemento == p.b.elemento {
        return false;
    }
    if !(q.z0 < p.z1 - TOL_Z && p.z0 < q.z1 - TOL_Z) {
        return false;
    }
    if (q.z0 <= p.z0 + TOL_Z && q.z1 >= p.z1 - TOL_Z) || (p.z0 <= q.z0 + TOL_Z && p.z1 >= q.z1 - TOL_Z) {
        return false;
    }
    let (hq, hp) = (q.z1 - q.z0, p.z1 - p.z0);
    hq > hp + TOL_Z || ((hq - hp).abs() <= TOL_Z && cmp_ordem(q, p) == Ordering::Less)
}

// ------------------------------------------------------------------------------------------------------------ recortar

/// `encontros._pedacos`: externos (pilha a partir do fim) com os furos de cada um.
fn pedacos(arvore: Vec<clipper::No>) -> Vec<(Vec<Pt>, Vec<Vec<Pt>>)> {
    let mut pilha: Vec<clipper::No> = arvore;
    let mut saida = Vec::new();
    while let Some(no) = pilha.pop() {
        if no.furo {
            continue;
        }
        let mut furos = Vec::with_capacity(no.filhos.len());
        for filho in no.filhos {
            furos.push(real(&filho.contorno));
            pilha.extend(filho.filhos);
        }
        saida.push((real(&no.contorno), furos));
    }
    saida
}

/// `encontros.recortar`
fn recortar(p: &Q, cortadores: &[&Q]) -> Result<Vec<Q>, Recusa> {
    if cortadores.is_empty() {
        return Ok(vec![p.clone()]);
    }
    let mut ints: Vec<(Caminho, bool)> = vec![(inteiro(&p.contorno), false)];
    for f in p.furos.iter() {
        ints.push((inteiro(f), false));
    }
    for q in cortadores {
        ints.push((inteiro(&q.contorno), true));
    }
    let caminhos: Vec<(&[(i64, i64)], bool)> = ints.iter().map(|(c, r)| (c.as_slice(), *r)).collect();
    let arvore = clipper::arvore(&caminhos, clipper::DIFERENCA, clipper::PAR_IMPAR, clipper::NAO_ZERO)?;
    let mut ps: Vec<(Vec<Pt>, Vec<Vec<Pt>>)> = pedacos(arvore)
        .into_iter()
        .filter(|(c, f)| area(c) - soma_py(f.iter().map(|x| area(x))) > AREA_MINIMA)
        .collect();
    // ordem estável dos sufixos: `min(contorno)`
    let mut minimos = Vec::with_capacity(ps.len());
    for (c, _) in &ps {
        let Some(mut m) = c.first().copied() else { return Err(Recusa) };
        for v in &c[1..] {
            if cmp_pt(v, &m) == Ordering::Less {
                m = *v;
            }
        }
        minimos.push(m);
    }
    let mut ordem: Vec<usize> = (0..ps.len()).collect();
    ordem.sort_by(|&a, &b| cmp_pt(&minimos[a], &minimos[b]));
    let mut tirados: Vec<Option<(Vec<Pt>, Vec<Vec<Pt>>)>> = ps.drain(..).map(Some).collect();
    let mut saida = Vec::with_capacity(ordem.len());
    for (k, i) in ordem.into_iter().enumerate() {
        let (c, f) = tirados[i].take().unwrap();
        let mut x = p.clone();
        if k > 0 {
            x.id = format!("{}~{}", p.id, k + 1);
        }
        x.contorno = Arc::new(anti_horario(c));
        x.furos = Arc::new(f.into_iter().map(anti_horario).collect());
        saida.push(x);
    }
    Ok(saida)
}

/// `encontros._sob_e_sobre`
fn sob_e_sobre(p: &Q, inteiros: &[&Q], parciais: &[&Q], ja: usize) -> Result<Vec<Q>, Recusa> {
    let mut saida = Vec::new();
    let mut k = ja;
    for (i, q) in parciais.iter().enumerate() {
        let a = inteiro(&p.contorno);
        let b = inteiro(&q.contorno);
        let inter = match clipper::caminhos(&[(&a, false), (&b, true)], clipper::INTERSECAO, clipper::NAO_ZERO,
                                            clipper::NAO_ZERO) {
            Ok(v) => v,
            Err(clipper::Erro::Falhou) => continue, // `except pyclipper.ClipperException: continue`
            Err(_) => return Err(Recusa),
        };
        let outros: Vec<&Q> = inteiros.iter().chain(parciais[..i].iter()).copied().collect();
        for (z0, z1) in [(p.z0, q.z0), (q.z1, p.z1)] {
            if z1 - z0 <= TOL_Z {
                continue;
            }
            for anel in &inter {
                let mut base = p.clone();
                base.contorno = Arc::new(real(anel));
                base.furos = Arc::new(Vec::new());
                for mut x in recortar(&base, &outros)? {
                    k += 1;
                    x.id = if k == 1 { p.id.clone() } else { format!("{}~{}", p.id, k) };
                    x.z0 = z0;
                    x.z1 = z1;
                    saida.push(x);
                }
            }
        }
    }
    Ok(saida)
}

// -------------------------------------------------------------------------------------------------------- cantos em L

/// `encontros._pontas`: [(meio, direção para fora)] das faces de ponta da faixa retangular da viga.
fn pontas(p: &Q) -> Vec<(Pt, Pt)> {
    let c = &p.contorno;
    if p.tipo() != "Viga" || c.len() != 4 {
        return Vec::new();
    }
    let lados: Vec<(Pt, Pt)> = (0..4).map(|k| (c[k], c[(k + 1) % 4])).collect();
    let comp: Vec<f64> = lados.iter().map(|&(a, b)| dist(a, b)).collect();
    let curtos = if comp[0] >= 2.0 * comp[1] {
        [1, 3]
    } else if comp[1] >= 2.0 * comp[0] {
        [0, 2]
    } else {
        return Vec::new();
    };
    let centro = (soma_py(c.iter().map(|v| v.0)) / 4.0, soma_py(c.iter().map(|v| v.1)) / 4.0);
    let mut saida = Vec::new();
    for k in curtos {
        let (a, b) = lados[k];
        let meio = ((a.0 + b.0) / 2.0, (a.1 + b.1) / 2.0);
        let (dx, dy) = (meio.0 - centro.0, meio.1 - centro.1);
        let mut n = py_hypot(dx, dy);
        if n == 0.0 {
            n = 1.0; // `math.hypot(dx, dy) or 1.0`
        }
        saida.push((meio, (dx / n, dy / n)));
    }
    saida
}

/// `encontros._esticar`
fn esticar(p: &Q, m: Pt, u: Pt, d: f64) -> Q {
    let novo: Vec<Pt> = p
        .contorno
        .iter()
        .map(|&c| {
            let na_ponta = (c.0 - m.0) * u.0 + (c.1 - m.1) * u.1 > -1e-9;
            if na_ponta {
                (c.0 + u.0 * d, c.1 + u.1 * d)
            } else {
                c
            }
        })
        .collect();
    let mut x = p.clone();
    x.contorno = Arc::new(novo);
    x
}

/// `encontros._saida_do_raio` (Cyrus–Beck)
fn saida_do_raio(o: Pt, u: Pt, contorno: &[Pt]) -> Option<f64> {
    let n = contorno.len();
    // `sum(...)` do Python (compensada) sobre os mesmos termos
    let area2 = soma_py((0..n).map(|k| contorno[k].0 * contorno[(k + 1) % n].1 - contorno[(k + 1) % n].0 * contorno[k].1));
    let sentido = if area2 > 0.0 { 1.0 } else { -1.0 };
    let (mut t0, mut t1) = (f64::NEG_INFINITY, f64::INFINITY);
    for k in 0..n {
        let (a, b) = (contorno[k], contorno[(k + 1) % n]);
        let (nx, ny) = (sentido * (b.1 - a.1), -sentido * (b.0 - a.0));
        let num = nx * (o.0 - a.0) + ny * (o.1 - a.1);
        let den = nx * u.0 + ny * u.1;
        if den.abs() < 1e-15 {
            if num > 1e-12 {
                return None;
            }
            continue;
        }
        let t = -num / den;
        if den > 0.0 {
            if t < t1 {
                t1 = t;
            }
        } else if t > t0 {
            t0 = t;
        }
    }
    if t0 > t1 + 1e-12 || t1 <= 1e-12 {
        return None;
    }
    Some(t1)
}

/// `encontros._convexo`
fn convexo(c: &[Pt]) -> bool {
    let n = c.len();
    let (mut pos, mut neg) = (false, false);
    for k in 0..n {
        let (a, b, d) = (c[k], c[(k + 1) % n], c[(k + 2) % n]);
        let z = (b.0 - a.0) * (d.1 - b.1) - (b.1 - a.1) * (d.0 - b.0);
        if z.abs() > 1e-12 {
            if z > 0.0 {
                pos = true;
            } else {
                neg = true;
            }
        }
    }
    !(pos && neg)
}

/// `encontros._alcance_da_ponta`
fn alcance_da_ponta(contorno: &[Pt], m: Pt, u: Pt, outro: &[Pt]) -> f64 {
    if outro.len() >= 3 && convexo(outro) {
        let mut saidas = Vec::new();
        let face = contorno.iter().filter(|c| ((c.0 - m.0) * u.0 + (c.1 - m.1) * u.1).abs() < 1e-6);
        for c in std::iter::once(&m).chain(face) {
            if let Some(t) = saida_do_raio(*c, u, outro) {
                saidas.push(t);
            }
        }
        let Some(&primeiro) = saidas.first() else { return 0.0 };
        let mut menor = primeiro;
        for &t in &saidas[1..] {
            if t < menor {
                menor = t;
            }
        }
        return menor;
    }
    let mut maior: Option<f64> = None;
    for c in outro {
        let v = (c.0 - m.0) * u.0 + (c.1 - m.1) * u.1;
        maior = Some(match maior {
            None => v,
            Some(a) => {
                if v > a {
                    v
                } else {
                    a
                }
            }
        });
    }
    maior.unwrap_or(f64::NAN) // `max(())` levantaria: contorno vazio nunca chega aqui (caixa recusa antes)
}

/// `encontros._cantos_do_grupo`: (id → viga esticada, id → trechos que a cortam).
fn cantos_do_grupo(grupo: &[Q]) -> Result<(HashMap<String, Q>, Vec<(String, Vec<Q>)>), Recusa> {
    let caixas: Vec<Caixa> = grupo.iter().map(|p| caixa(&p.contorno)).collect::<Result<_, _>>()?;
    let mut grade: HashMap<(i64, i64), Vec<usize>> = HashMap::new();
    for (k, c) in caixas.iter().enumerate() {
        for i in (c.0 / CELULA).floor() as i64..=(c.2 / CELULA).floor() as i64 {
            for j in (c.1 / CELULA).floor() as i64..=(c.3 / CELULA).floor() as i64 {
                grade.entry((i, j)).or_default().push(k);
            }
        }
    }
    let mut pares: Vec<(usize, usize)> = Vec::new();
    for lista in grade.values() {
        for &a in lista {
            for &b in lista {
                if a < b {
                    pares.push((a, b));
                }
            }
        }
    }
    pares.sort_unstable();
    pares.dedup();
    let pts: Vec<Vec<(Pt, Pt)>> = grupo.iter().map(pontas).collect();
    // irmãos (trechos do mesmo elemento), na ordem
    let mut por_elemento: Vec<(String, Vec<usize>)> = Vec::new();
    let mut idx_elem: HashMap<&str, usize> = HashMap::new();
    for (k, p) in grupo.iter().enumerate() {
        match idx_elem.get(p.b.elemento.as_str()) {
            Some(&i) => por_elemento[i].1.push(k),
            None => {
                idx_elem.insert(p.b.elemento.as_str(), por_elemento.len());
                por_elemento.push((p.b.elemento.clone(), vec![k]));
            }
        }
    }
    let mut continua: HashSet<(usize, usize)> = HashSet::new();
    for (_, irmaos) in &por_elemento {
        for &p in irmaos {
            for (k, &(m, u)) in pts[p].iter().enumerate() {
                let achou = irmaos.iter().any(|&o| {
                    o != p
                        && pts[o].iter().any(|&(m2, u2)| {
                            dist(m, m2) < TOL_PONTA && (u.0 * u2.1 - u.1 * u2.0).abs() < 0.1 && u.0 * u2.0 + u.1 * u2.1 < 0.0
                        })
                });
                if achou {
                    continua.insert((p, k));
                }
            }
        }
    }
    // esticar: id → [(chave, (m, u, alcance))] na ordem de entrada
    let mut esticar_: Vec<(usize, Vec<((f64, f64), (Pt, Pt, f64))>)> = Vec::new();
    let mut cortar: Vec<(String, Vec<Q>)> = Vec::new();
    for (a, b) in pares {
        let (p, q) = (&grupo[a], &grupo[b]);
        if !tocam(&caixas[a], &caixas[b]) || !(p.z0 < q.z1 - TOL_Z && q.z0 < p.z1 - TOL_Z) {
            continue;
        }
        let pp: Vec<(Pt, Pt)> = pts[a]
            .iter()
            .enumerate()
            .filter(|(k, (m, _))| !continua.contains(&(a, *k)) && ponto_no_poligono_cru(m.0, m.1, &q.contorno) != FORA)
            .map(|(_, &x)| x)
            .collect();
        let pq: Vec<(Pt, Pt)> = pts[b]
            .iter()
            .enumerate()
            .filter(|(k, (m, _))| !continua.contains(&(b, *k)) && ponto_no_poligono_cru(m.0, m.1, &p.contorno) != FORA)
            .map(|(_, &x)| x)
            .collect();
        if pp.is_empty() || pq.is_empty() {
            continue;
        }
        let ((mp, up), (mq, uq)) = (pp[0], pq[0]);
        if (up.0 * uq.1 - up.1 * uq.0).abs() < 0.1 {
            continue;
        }
        let mesmo = p.b.elemento == q.b.elemento;
        if mesmo {
            let sp: HashSet<(u64, u64)> =
                p.contorno.iter().map(|&(x, y)| (chave_f(arredondar(x, 9)), chave_f(arredondar(y, 9)))).collect();
            let sq: HashSet<(u64, u64)> =
                q.contorno.iter().map(|&(x, y)| (chave_f(arredondar(x, 9)), chave_f(arredondar(y, 9)))).collect();
            if sp.intersection(&sq).count() >= 2 {
                continue;
            }
        }
        let (primeiro, segundo) = if p.id < q.id { (a, b) } else { (b, a) };
        for (x, outro, m, u) in [(a, b, mp, up), (b, a, mq, uq)] {
            if mesmo && x == segundo {
                continue;
            }
            let alcance = alcance_da_ponta(&grupo[x].contorno, m, u, &grupo[outro].contorno);
            if alcance > 0.0 {
                let chave = (arredondar(m.0, 6), arredondar(m.1, 6));
                let pos = match esticar_.iter().position(|(i, _)| grupo[*i].id == grupo[x].id) {
                    Some(i) => i,
                    None => {
                        esticar_.push((x, Vec::new()));
                        esticar_.len() - 1
                    }
                };
                let cantos = &mut esticar_[pos].1;
                match cantos.iter().position(|(k, _)| k.0 == chave.0 && k.1 == chave.1) {
                    Some(i) => {
                        if alcance > cantos[i].1 .2 {
                            cantos[i].1 = (m, u, alcance);
                        }
                    }
                    None => cantos.push((chave, (m, u, alcance))),
                }
            }
        }
        if mesmo {
            let id = grupo[segundo].id.clone();
            match cortar.iter().position(|(k, _)| *k == id) {
                Some(i) => cortar[i].1.push(grupo[primeiro].clone()),
                None => cortar.push((id, vec![grupo[primeiro].clone()])),
            }
        }
    }
    // `por_id = {p.id: p for p in grupo}`: ids únicos (conferido antes)
    let mut trocar = HashMap::new();
    for (x, cantos) in esticar_ {
        let mut atual = grupo[x].clone();
        for (_, (m, u, alcance)) in cantos {
            atual = esticar(&atual, m, u, alcance);
        }
        trocar.insert(grupo[x].id.clone(), atual);
    }
    Ok((trocar, cortar))
}

/// Chave de conjunto de um float como no Python (`-0.0 == 0.0`).
fn chave_f(x: f64) -> u64 {
    if x == 0.0 {
        0
    } else {
        x.to_bits()
    }
}

/// `encontros.fechar_cantos`
fn fechar_cantos(todos: Vec<Q>) -> Result<Vec<Q>, Recusa> {
    let mut grupos: Vec<((String, i64), Vec<Q>)> = Vec::new();
    let mut idx: HashMap<(String, i64), usize> = HashMap::new();
    for p in &todos {
        if p.tipo() == "Viga" && !pontas(p).is_empty() {
            let g = (p.b.pavimento.clone(), p.b.ocorrencia);
            match idx.get(&g) {
                Some(&i) => grupos[i].1.push(p.clone()),
                None => {
                    idx.insert(g.clone(), grupos.len());
                    grupos.push((g, vec![p.clone()]));
                }
            }
        }
    }
    let mut trocar: HashMap<String, Q> = HashMap::new();
    let mut cortar: HashMap<String, Vec<Q>> = HashMap::new();
    for (_, grupo) in &grupos {
        let (t, c) = cantos_do_grupo(grupo)?;
        trocar.extend(t);
        for (k, v) in c {
            cortar.entry(k).or_default().extend(v);
        }
    }
    let mut saida = Vec::with_capacity(todos.len());
    for p in todos {
        let novo = trocar.get(&p.id).cloned().unwrap_or_else(|| p.clone());
        if let Some(cs) = cortar.get(&p.id) {
            let cs: Vec<Q> = cs.iter().map(|q| trocar.get(&q.id).cloned().unwrap_or_else(|| q.clone())).collect();
            let refs: Vec<&Q> = cs.iter().collect();
            for (k, mut x) in recortar(&novo, &refs)?.into_iter().enumerate() {
                if k > 0 {
                    x.id = format!("{}^{}", p.id, k + 1);
                }
                saida.push(x);
            }
        } else {
            saida.push(novo);
        }
    }
    Ok(saida)
}

// ---------------------------------------------------------------------------------------------- vizinhança da edição

const TIPOS_QUE_CORTAM: [&str; 5] = ["Pilar", "Viga", "Laje", "Sapata", "Bloco"];

/// `encontros._vizinhanca_da_edicao`: índices dos prismas da edição e dos que podem mexer neles, na ordem.
fn vizinhanca(prismas: &[Resumo], somente: &FxConj<u32>) -> Vec<usize> {
    let mut faixas: Vec<(f64, f64)> = Vec::new();
    let mut grupos: FxMapa<(u32, i64), (f64, f64)> = FxMapa::default();
    for p in prismas {
        if somente.contains(&p.num_elemento) {
            faixas.push((p.z0, p.z1));
        }
        if p.viga {
            let g = grupos.entry((p.num_pavimento, p.ocorrencia)).or_insert((p.z0, p.z1));
            if p.z0 < g.0 {
                g.0 = p.z0;
            }
            if p.z1 > g.1 {
                g.1 = p.z1;
            }
        }
    }
    if faixas.is_empty() {
        return Vec::new();
    }
    faixas.sort_by(|a, b| cmp_pt(a, b));
    let mut juntas: Vec<(f64, f64)> = Vec::new();
    for (z0, z1) in faixas {
        match juntas.last_mut() {
            Some(j) if z0 - TOL_Z <= j.1 => {
                let n = z1 + TOL_Z;
                if n > j.1 {
                    j.1 = n; // `max(juntas[-1][1], z1 + TOL_Z)`
                }
            }
            _ => juntas.push((z0 - TOL_Z, z1 + TOL_Z)),
        }
    }
    let toca = |z0: f64, z1: f64| -> bool {
        // `bisect_right(inicios, z1) - 1`: a última faixa que começa até z1
        let k = juntas.partition_point(|j| j.0 <= z1);
        k >= 1 && juntas[k - 1].1 >= z0
    };
    let perto: FxConj<(u32, i64)> = grupos.iter().filter(|(_, &(z0, z1))| toca(z0, z1)).map(|(g, _)| *g).collect();
    (0..prismas.len())
        .filter(|&i| {
            let p = &prismas[i];
            somente.contains(&p.num_elemento)
                || (p.corta && if p.viga { perto.contains(&(p.num_pavimento, p.ocorrencia)) } else { toca(p.z0, p.z1) })
        })
        .collect()
}

// ------------------------------------------------------------------------------------------------- estacas e emendas

/// `encontros.area_em_comum`
fn area_em_comum(p1: &[Pt], p2: &[Pt]) -> Result<f64, Recusa> {
    let (a, b) = (inteiro(p1), inteiro(p2));
    match clipper::caminhos(&[(&a, false), (&b, true)], clipper::INTERSECAO, clipper::NAO_ZERO, clipper::NAO_ZERO) {
        Ok(partes) => Ok(soma_py(partes.iter().map(|c| clipper::area(c).abs())) / (ESCALA * ESCALA)),
        Err(clipper::Erro::Falhou) => Ok(0.0),
        Err(_) => Err(Recusa),
    }
}

/// `encontros._aparar_estacas`
fn aparar_estacas(saida: &mut [(String, Vec<Q>)], todos: &[Q]) -> Result<(), Recusa> {
    let apoios: Vec<&Q> = todos.iter().filter(|q| (q.tipo() == "Bloco" || q.tipo() == "Sapata") && !q.b.malha).collect();
    if apoios.is_empty() {
        return Ok(());
    }
    for (_, lista) in saida.iter_mut() {
        for p in lista.iter_mut() {
            if p.tipo() != "Estaca" || p.b.malha {
                continue;
            }
            let a = area(&p.contorno);
            for q in &apoios {
                if !(q.z0 + TOL_Z < p.z1 && p.z0 < q.z0 - TOL_Z) {
                    continue;
                }
                if !tocam(&caixa(&q.contorno)?, &caixa(&p.contorno)?) {
                    continue;
                }
                if area_em_comum(&p.contorno, &q.contorno)? >= a * (1.0 - 1e-4) {
                    p.z1 = q.z0;
                }
            }
        }
    }
    Ok(())
}

/// `encontros._aneis_da_malha`
fn aneis_da_malha(contorno: &[Pt], furos: &[Vec<Pt>]) -> Vec<Vec<Pt>> {
    fn aberto(a: &[Pt]) -> Vec<Pt> {
        let mut v = a.to_vec();
        if v.len() > 1 && v[0] == v[v.len() - 1] {
            v.pop();
        }
        v
    }
    let mut c = aberto(contorno);
    if area_assinada(&c) < 0.0 {
        c.reverse();
    }
    let mut saida = vec![c];
    for f in furos {
        let mut f = aberto(f);
        if area_assinada(&f) > 0.0 {
            f.reverse();
        }
        saida.push(f);
    }
    saida
}

/// `encontros._contido`: o segmento ab está sobre o segmento cd.
fn contido(a: Pt, b: Pt, c: Pt, d: Pt) -> bool {
    let tol = 1e-6;
    let (dx, dy) = (d.0 - c.0, d.1 - c.1);
    let n2 = dx * dx + dy * dy;
    if n2 < tol * tol {
        return false;
    }
    let n = n2.sqrt();
    for q in [a, b] {
        if ((q.0 - c.0) * dy - (q.1 - c.1) * dx).abs() / n > tol {
            return false;
        }
        let t = ((q.0 - c.0) * dx + (q.1 - c.1) * dy) / n2;
        if t < -tol / n || t > 1.0 + tol / n {
            return false;
        }
    }
    true
}

/// `np.minimum`/`np.maximum` de dois floats sem NaN.
fn mn(a: f64, b: f64) -> f64 {
    if a <= b {
        a
    } else {
        b
    }
}
fn mx(a: f64, b: f64) -> f64 {
    if a >= b {
        a
    } else {
        b
    }
}

/// `encontros._marcas_de_emenda`
fn marcas_de_emenda(contorno: &[Pt], furos: &[Vec<Pt>], acima: &[&Q], abaixo: &[&Q]) -> HashSet<(usize, usize, u8)> {
    let mut lados_p: Vec<(usize, usize, Pt, Pt, Pt)> = Vec::new();
    for (ia, anel) in aneis_da_malha(contorno, furos).iter().enumerate() {
        let m = anel.len();
        for i in 0..m {
            let (a, b) = (anel[i], anel[(i + 1) % m]);
            let comp = dist(a, b);
            if comp < 1e-9 {
                continue;
            }
            let meio = ((a.0 + b.0) / 2.0, (a.1 + b.1) / 2.0);
            let dentro = (meio.0 - (b.1 - a.1) / comp * 1e-3, meio.1 + (b.0 - a.0) / comp * 1e-3);
            lados_p.push((ia, i, a, b, dentro));
        }
    }
    let mut marcas = HashSet::new();
    if lados_p.is_empty() {
        return marcas;
    }
    for (cota, vizinhos) in [(1u8, acima), (0u8, abaixo)] {
        for q in vizinhos {
            let lados_q: Vec<(Pt, Pt)> = aneis_da_malha(&q.contorno, &q.furos)
                .iter()
                .flat_map(|an| (0..an.len()).map(move |j| (an[j], an[(j + 1) % an.len()])).collect::<Vec<_>>())
                .collect();
            if lados_q.is_empty() {
                continue;
            }
            let caixas_q: Vec<(f64, f64, f64, f64)> = lados_q
                .iter()
                .map(|&(c, d)| (mn(c.0, d.0) - FOLGA_CAIXA, mx(c.0, d.0) + FOLGA_CAIXA, mn(c.1, d.1) - FOLGA_CAIXA,
                                mx(c.1, d.1) + FOLGA_CAIXA))
                .collect();
            // a caixa de um lado de q só serve se contém a do lado de p, e então contém o canto (xa, ya) dele: basta
            // olhar os lados de q da célula desse canto (as mesmas comparações, só nos que podem passar)
            let mut grade: FxMapa<(i64, i64), Vec<usize>> = FxMapa::default();
            for (j, cq) in caixas_q.iter().enumerate() {
                let (i0, i1, j0, j1) = ((cq.0 / GRADE_LADOS).floor() as i64, (cq.1 / GRADE_LADOS).floor() as i64,
                                        (cq.2 / GRADE_LADOS).floor() as i64, (cq.3 / GRADE_LADOS).floor() as i64);
                if (i1 - i0 + 1).saturating_mul(j1 - j0 + 1) > 4096 {
                    grade.entry((i64::MIN, i64::MIN)).or_default().push(j); // lado enorme: sempre olhado
                    continue;
                }
                for i in i0..=i1 {
                    for k in j0..=j1 {
                        grade.entry((i, k)).or_default().push(j);
                    }
                }
            }
            let enormes = grade.get(&(i64::MIN, i64::MIN)).cloned().unwrap_or_default();
            let mut sobre = Vec::new();
            for (i, &(ia, iv, a, b, _)) in lados_p.iter().enumerate() {
                let (xa, xb, ya, yb) = (mn(a.0, b.0), mx(a.0, b.0), mn(a.1, b.1), mx(a.1, b.1));
                let celula = ((xa / GRADE_LADOS).floor() as i64, (ya / GRADE_LADOS).floor() as i64);
                let passa = |&j: &usize| {
                    let cq = &caixas_q[j];
                    let (c, d) = lados_q[j];
                    cq.0 <= xa && xb <= cq.1 && cq.2 <= ya && yb <= cq.3 && contido(a, b, c, d)
                };
                let ok = grade.get(&celula).map_or(false, |v| v.iter().any(passa)) || enormes.iter().any(passa);
                if ok && !marcas.contains(&(ia, iv, cota)) {
                    sobre.push(i);
                }
            }
            if sobre.is_empty() {
                continue;
            }
            let furos_q = FurosTriados::de(&q.furos);
            for i in sobre {
                let (ia, iv, _, _, dentro) = lados_p[i];
                if ponto_no_poligono_cru(dentro.0, dentro.1, &q.contorno) == DENTRO && furos_q.fora_de_todos(dentro) {
                    marcas.insert((ia, iv, cota));
                }
            }
        }
    }
    marcas
}

/// Os furos de uma planta com a caixa de cada um numa grade: `fora_de_todos(p)` = `all(ponto_no_poligono(p, f) == FORA)`
/// (a parte dos furos de `Regiao.dentro`), mas só percorre os furos cuja caixa, com a folga 2·TOL que o próprio
/// `ponto_no_poligono` usa para dizer FORA sem olhar os lados, contém o ponto (a laje nervurada tem 1.400 furos).
struct FurosTriados<'a> {
    furos: &'a [Vec<Pt>],
    caixas: Vec<(f64, f64, f64, f64)>,
    grade: FxMapa<(i64, i64), Vec<usize>>,
    soltos: Vec<usize>, // furo vazio ou caixa enorme: sempre olhado
}

impl<'a> FurosTriados<'a> {
    fn de(furos: &'a [Vec<Pt>]) -> Self {
        let folga = 2.0 * 1e-6; // 2·poligonos.TOL, como em `ponto_no_poligono`
        let mut caixas = Vec::with_capacity(furos.len());
        let mut grade: FxMapa<(i64, i64), Vec<usize>> = FxMapa::default();
        let mut soltos = Vec::new();
        for (k, f) in furos.iter().enumerate() {
            let Some(&(x, y)) = f.first() else {
                caixas.push((0.0, 0.0, 0.0, 0.0));
                soltos.push(k);
                continue;
            };
            let (mut x0, mut x1, mut y0, mut y1) = (x, x, y, y);
            for &(x, y) in f {
                x0 = x0.min(x);
                x1 = x1.max(x);
                y0 = y0.min(y);
                y1 = y1.max(y);
            }
            let c = (x0 - folga, x1 + folga, y0 - folga, y1 + folga);
            caixas.push(c);
            let (i0, i1, j0, j1) = ((c.0 / GRADE_LADOS).floor() as i64, (c.1 / GRADE_LADOS).floor() as i64,
                                    (c.2 / GRADE_LADOS).floor() as i64, (c.3 / GRADE_LADOS).floor() as i64);
            if !(i0 <= i1 && j0 <= j1) || (i1 - i0 + 1).saturating_mul(j1 - j0 + 1) > 4096 {
                soltos.push(k);
                continue;
            }
            for i in i0..=i1 {
                for j in j0..=j1 {
                    grade.entry((i, j)).or_default().push(k);
                }
            }
        }
        FurosTriados { furos, caixas, grade, soltos }
    }

    fn fora_de_todos(&self, p: Pt) -> bool {
        let olhar = |&k: &usize| {
            let c = &self.caixas[k];
            // fora da caixa com folga: `ponto_no_poligono` diria FORA sem olhar os lados
            if !self.furos[k].is_empty() && (p.0 < c.0 || p.0 > c.1 || p.1 < c.2 || p.1 > c.3) {
                return true;
            }
            ponto_no_poligono_cru(p.0, p.1, &self.furos[k]) == FORA
        };
        let celula = ((p.0 / GRADE_LADOS).floor() as i64, (p.1 / GRADE_LADOS).floor() as i64);
        self.grade.get(&celula).map_or(true, |v| v.iter().all(olhar)) && self.soltos.iter().all(olhar)
    }
}

/// `encontros.marcar_emendas`, menos os elementos de `pular` (os do recorte 3D, marcados no Python depois do corte).
fn marcar_emendas(saida: &mut [(String, Vec<Q>)], pular: &HashSet<String>) {
    let conta = |p: &Q| !p.b.malha && p.tipo() != "Cubeta" && p.tipo() != "Enchimento";
    // (lista, prisma, acima, abaixo) de cada prisma com vizinho do mesmo elemento logo acima ou abaixo
    let mut tarefas: Vec<(usize, usize, Vec<usize>, Vec<usize>)> = Vec::new();
    for (l, (elemento, lista)) in saida.iter().enumerate() {
        if pular.contains(elemento) {
            continue;
        }
        // os grupos são por elemento_id: todos os prismas da lista são do mesmo elemento
        let grupo: Vec<usize> = (0..lista.len()).filter(|&k| conta(&lista[k])).collect();
        if grupo.len() < 2 {
            continue;
        }
        for &k in &grupo {
            let p = &lista[k];
            let acima: Vec<usize> = grupo.iter().copied().filter(|&j| j != k && (lista[j].z0 - p.z1).abs() <= TOL_Z).collect();
            let abaixo: Vec<usize> = grupo.iter().copied().filter(|&j| j != k && (lista[j].z1 - p.z0).abs() <= TOL_Z).collect();
            if !acima.is_empty() || !abaixo.is_empty() {
                tarefas.push((l, k, acima, abaixo));
            }
        }
    }
    let marcas: Vec<Vec<(usize, usize, u8)>> = {
        let leitura: &[(String, Vec<Q>)] = saida;
        let trabalho: usize = tarefas
            .iter()
            .map(|(l, k, a, b)| {
                let vertices = |q: &Q| q.contorno.len() + q.furos.iter().map(|f| f.len()).sum::<usize>();
                vertices(&leitura[*l].1[*k]) * (1 + a.len() + b.len())
            })
            .sum();
        em_paralelo(tarefas.len(), trabalho, |t| {
            let (l, k, acima, abaixo) = &tarefas[t];
            let lista = &leitura[*l].1;
            marcas_guardadas(&lista[*k], &acima.iter().map(|&j| &lista[j]).collect::<Vec<_>>(),
                             &abaixo.iter().map(|&j| &lista[j]).collect::<Vec<_>>())
        })
    };
    for ((l, k, _, _), m) in tarefas.iter().zip(marcas) {
        if !m.is_empty() {
            saida[*l].1[*k].emendas = Some(m);
        }
    }
}

/// Planta de um prisma como chave das emendas guardadas (comparada por valor, como a `lru_cache` de
/// `_marcas_de_emenda`: −0,0 = 0,0).
type Planta = (Arc<Vec<Pt>>, Arc<Vec<Vec<Pt>>>);

fn mesma_planta(a: &Planta, b: &Planta) -> bool {
    let pts = |x: &[Pt], y: &[Pt]| x.len() == y.len() && x.iter().zip(y).all(|(p, q)| p.0 == q.0 && p.1 == q.1);
    (Arc::ptr_eq(&a.0, &b.0) || pts(&a.0, &b.0))
        && (Arc::ptr_eq(&a.1, &b.1) || (a.1.len() == b.1.len() && a.1.iter().zip(b.1.iter()).all(|(x, y)| pts(x, y))))
}

fn espalhar_planta(h: &mut Fx, p: &Planta) {
    use std::hash::Hasher;
    h.write_u64(p.0.len() as u64);
    for &(x, y) in p.0.iter() {
        h.write_u64(chave_f(x));
        h.write_u64(chave_f(y));
    }
    h.write_u64(p.1.len() as u64);
    for f in p.1.iter() {
        h.write_u64(f.len() as u64);
        for &(x, y) in f {
            h.write_u64(chave_f(x));
            h.write_u64(chave_f(y));
        }
    }
}

struct EmendaGuardada {
    p: Planta,
    acima: Vec<Planta>,
    abaixo: Vec<Planta>,
    marcas: Vec<(usize, usize, u8)>,
}

/// As emendas já feitas, pela planta do prisma e dos vizinhos (como a `lru_cache` de `_marcas_de_emenda`: a laje
/// nervurada repetida nos pavimentos tipo não é refeita em cada um a cada comando). Até `EMENDAS_MAX` entradas.
static EMENDAS: Mutex<Option<FxMapa<u64, Vec<EmendaGuardada>>>> = Mutex::new(None);
const EMENDAS_MAX: usize = 4096;

fn marcas_guardadas(p: &Q, acima: &[&Q], abaixo: &[&Q]) -> Vec<(usize, usize, u8)> {
    use std::hash::Hasher;
    let planta = |q: &Q| -> Planta { (q.contorno.clone(), q.furos.clone()) };
    let chave_p = planta(p);
    let (pa, pb): (Vec<Planta>, Vec<Planta>) = (acima.iter().map(|q| planta(q)).collect(), abaixo.iter().map(|q| planta(q)).collect());
    let mut h = Fx::default();
    espalhar_planta(&mut h, &chave_p);
    h.write_u64(pa.len() as u64);
    pa.iter().for_each(|x| espalhar_planta(&mut h, x));
    h.write_u64(pb.len() as u64);
    pb.iter().for_each(|x| espalhar_planta(&mut h, x));
    let chave = h.finish();
    let iguais = |g: &EmendaGuardada| {
        mesma_planta(&g.p, &chave_p)
            && g.acima.len() == pa.len()
            && g.acima.iter().zip(&pa).all(|(x, y)| mesma_planta(x, y))
            && g.abaixo.len() == pb.len()
            && g.abaixo.iter().zip(&pb).all(|(x, y)| mesma_planta(x, y))
    };
    {
        let guarda = EMENDAS.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(g) = guarda.as_ref().and_then(|m| m.get(&chave)).and_then(|v| v.iter().find(|g| iguais(g))) {
            return g.marcas.clone();
        }
    }
    let mut marcas: Vec<(usize, usize, u8)> = marcas_de_emenda(&p.contorno, &p.furos, acima, abaixo).into_iter().collect();
    marcas.sort_unstable();
    let mut guarda = EMENDAS.lock().unwrap_or_else(|e| e.into_inner());
    let m = guarda.get_or_insert_with(FxMapa::default);
    if m.len() >= EMENDAS_MAX {
        m.clear();
    }
    m.entry(chave).or_default().push(EmendaGuardada { p: chave_p, acima: pa, abaixo: pb, marcas: marcas.clone() });
    marcas
}

// ------------------------------------------------------------------------------------------------------ em paralelo

const PARALELO_A_PARTIR: usize = 20_000;

/// `f(0..n)` repartido entre os núcleos do processador (menos um, que fica para a tela), na ordem dos índices. As contas
/// de cada índice são independentes (um alvo do recorte, um prisma das emendas): o resultado é o mesmo da volta em série.
/// `trabalho`: vértices envolvidos; abaixo de `PARALELO_A_PARTIR` a volta em série sai antes de as linhas começarem.
fn em_paralelo<T: Send, F: Fn(usize) -> T + Sync>(n: usize, trabalho: usize, f: F) -> Vec<T> {
    let linhas = if trabalho < PARALELO_A_PARTIR {
        1
    } else {
        std::thread::available_parallelism().map_or(1, |x| x.get()).saturating_sub(1).clamp(1, 8).min(n)
    };
    if linhas <= 1 {
        return (0..n).map(&f).collect();
    }
    let proximo = std::sync::atomic::AtomicUsize::new(0);
    let mut partes: Vec<Vec<(usize, T)>> = std::thread::scope(|escopo| {
        let tarefas: Vec<_> = (0..linhas)
            .map(|_| {
                escopo.spawn(|| {
                    let mut feitos = Vec::new();
                    loop {
                        let i = proximo.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        if i >= n {
                            break;
                        }
                        feitos.push((i, f(i)));
                    }
                    feitos
                })
            })
            .collect();
        tarefas.into_iter().map(|t| t.join().expect("linha do recorte")).collect()
    });
    let mut saida: Vec<Option<T>> = (0..n).map(|_| None).collect();
    for parte in partes.iter_mut() {
        for (i, x) in parte.drain(..) {
            saida[i] = Some(x);
        }
    }
    saida.into_iter().map(|x| x.unwrap()).collect()
}

// --------------------------------------------------------------------------------------------- recorte da edição

const CORTADOS_3D: [(&str, &[&str]); 2] = [("VigaAlavanca", &["Sapata", "Bloco"]), ("Escada", &["Laje", "Viga", "Pilar"])];

fn caixa_3d(p: &Q) -> Result<[f64; 6], Recusa> {
    let c = caixa(&p.contorno)?;
    Ok([c.0, c.1, p.z0, c.2, c.3, p.z1])
}

struct Saida {
    pecas: Vec<(String, Vec<Q>)>,
    todos: Vec<Q>,
}

/// O recorte da edição (`_recortar_encontros(prismas, somente)`), sem o recorte em 3D (marcado para o Python).
fn recortar_edicao_cru(enderecos: &[usize], resumos: &[Resumo], somente: &FxConj<u32>) -> Result<Saida, Recusa> {
    let viz = vizinhanca(resumos, somente);
    let prs = prismas_de(enderecos, &viz).ok_or(Recusa)?;
    let entrada: Vec<Q> = viz.iter().zip(prs.iter()).map(|(&i, pr)| Q::de(i, pr)).collect();
    let mut ids = HashSet::with_capacity(entrada.len());
    if !entrada.iter().all(|p| ids.insert(p.id.as_str())) {
        return Err(Recusa); // IDs repetidos: os dicionários da referência por ID mudariam o resultado
    }
    let todos = fechar_cantos(entrada)?;
    let mut ids = HashSet::with_capacity(todos.len());
    if !todos.iter().all(|p| ids.insert(p.id.as_str())) {
        return Err(Recusa);
    }
    let alvos: Vec<usize> = (0..todos.len()).filter(|&i| somente.contains(&todos[i].b.num_elemento)).collect();
    let mut cortadores: Vec<usize> = (0..todos.len()).filter(|&i| matches!(todos[i].tipo(), "Pilar" | "Viga")).collect();
    let mut caixas: HashMap<usize, Caixa> = HashMap::new();
    for &i in &alvos {
        caixas.insert(i, caixa(&todos[i].contorno)?);
    }
    if !alvos.is_empty() {
        let cs: Vec<&Caixa> = alvos.iter().map(|i| &caixas[i]).collect();
        let mut u = *cs[0];
        for c in &cs[1..] {
            if c.0 < u.0 {
                u.0 = c.0;
            }
            if c.1 < u.1 {
                u.1 = c.1;
            }
            if c.2 > u.2 {
                u.2 = c.2;
            }
            if c.3 > u.3 {
                u.3 = c.3;
            }
        }
        let mut ficam = Vec::new();
        for &q in &cortadores {
            if tocam(&u, &caixa(&todos[q].contorno)?) {
                ficam.push(q);
            }
        }
        cortadores = ficam;
    }
    for &q in &cortadores {
        if !caixas.contains_key(&q) {
            caixas.insert(q, caixa(&todos[q].contorno)?);
        }
    }
    let celulas = |c: &Caixa, z0: f64, z1: f64| -> Vec<(i64, i64, i64)> {
        let mut v = Vec::new();
        for k in (z0 / CELULA_Z).floor() as i64..=(z1 / CELULA_Z).floor() as i64 {
            for i in (c.0 / CELULA).floor() as i64..=(c.2 / CELULA).floor() as i64 {
                for j in (c.1 / CELULA).floor() as i64..=(c.3 / CELULA).floor() as i64 {
                    v.push((i, j, k));
                }
            }
        }
        v
    };
    let mut indice: HashMap<(i64, i64, i64), Vec<usize>> = HashMap::new();
    for &q in &cortadores {
        for cel in celulas(&caixas[&q], todos[q].z0, todos[q].z1) {
            indice.entry(cel).or_default().push(q);
        }
    }
    let mut pecas: Vec<(String, Vec<Q>)> = Vec::new();
    let mut pos_elem: HashMap<String, usize> = HashMap::new();
    let um_alvo = |k: usize| -> Result<Vec<Q>, Recusa> {
        let a = alvos[k];
        let p = &todos[a];
        let cp = caixas[&a];
        let (mut vistos, mut parciais): (Vec<usize>, Vec<usize>) = (Vec::new(), Vec::new());
        let (mut sv, mut sp): (FxConj<usize>, FxConj<usize>) = (FxConj::default(), FxConj::default());
        for cel in celulas(&cp, p.z0, p.z1) {
            if let Some(lista) = indice.get(&cel) {
                for &q in lista {
                    let qq = &todos[q];
                    if !sv.contains(&q) && tocam(&caixas[&q], &cp) && ganha(qq, p) {
                        sv.insert(q);
                        vistos.push(q);
                    } else if !sp.contains(&q) && tocam(&caixas[&q], &cp) && ganha_em_parte(qq, p) {
                        sp.insert(q);
                        parciais.push(q);
                    }
                }
            }
        }
        let inteiros: Vec<&Q> = vistos.iter().map(|&q| &todos[q]).collect();
        let pars: Vec<&Q> = parciais.iter().map(|&q| &todos[q]).collect();
        let todos_cortadores: Vec<&Q> = inteiros.iter().chain(pars.iter()).copied().collect();
        let mut ps = recortar(p, &todos_cortadores)?;
        let ja = ps.len();
        ps.extend(sob_e_sobre(p, &inteiros, &pars, ja)?);
        Ok(ps)
    };
    let trabalho: usize = alvos.iter().map(|&a| todos[a].contorno.len() + todos[a].furos.iter().map(|f| f.len()).sum::<usize>()).sum();
    for (k, ps) in em_paralelo(alvos.len(), trabalho, um_alvo).into_iter().enumerate() {
        let ps = ps?;
        let p = &todos[alvos[k]];
        match pos_elem.get(&p.b.elemento) {
            Some(&i) => pecas[i].1.extend(ps),
            None => {
                pos_elem.insert(p.b.elemento.clone(), pecas.len());
                pecas.push((p.b.elemento.clone(), ps));
            }
        }
    }
    aparar_estacas(&mut pecas, &todos)?;
    // `_recortar_em_3d`: os cortadores de cada peça ficam marcados para o Python cortar a malha
    let tipos3d = ["Sapata", "Bloco", "Laje", "Viga", "Pilar"];
    let cort3d: Vec<usize> = (0..todos.len()).filter(|&i| tipos3d.contains(&todos[i].tipo())).collect();
    let mut pular: HashSet<String> = HashSet::new();
    if !cort3d.is_empty() {
        let cx3: HashMap<usize, [f64; 6]> = cort3d.iter().map(|&i| Ok((i, caixa_3d(&todos[i])?))).collect::<Result<_, Recusa>>()?;
        for (elemento, lista) in pecas.iter_mut() {
            for p in lista.iter_mut() {
                let Some(&(_, aceitos)) = CORTADOS_3D.iter().find(|(t, _)| *t == p.tipo()) else { continue };
                let cp = caixa_3d(p)?;
                let perto: Vec<usize> = cort3d
                    .iter()
                    .copied()
                    .filter(|&q| {
                        let qq = &todos[q];
                        let c = &cx3[&q];
                        aceitos.contains(&qq.tipo())
                            && qq.b.elemento != p.b.elemento
                            && (0..3).all(|i| c[i] < cp[i + 3] - TOL_Z && cp[i] < c[i + 3] - TOL_Z)
                    })
                    .collect();
                if !perto.is_empty() {
                    p.perto3d = Some(perto);
                    pular.insert(elemento.clone());
                }
            }
        }
    }
    marcar_emendas(&mut pecas, &pular);
    Ok(Saida { pecas, todos })
}

// ---------------------------------------------------------------------------------------------------------- Python

fn tupla_pts<'py>(py: Python<'py>, v: &[Pt]) -> PyResult<Bound<'py, PyTuple>> {
    PyTuple::new(py, v.iter().map(|&(x, y)| (x, y)))
}

fn mesmo_pts(a: &[Pt], b: &[Pt]) -> bool {
    a.len() == b.len() && a.iter().zip(b).all(|(p, q)| p.0.to_bits() == q.0.to_bits() && p.1.to_bits() == q.1.to_bits())
}

/// O que mudou da peça em relação ao prisma de origem: (origem, id, contorno, furos, z0, z1, emendas, cortadores 3D),
/// `None` onde não mudou.
fn peca_py<'py>(py: Python<'py>, p: &Q) -> PyResult<Bound<'py, PyTuple>> {
    let b = &p.b;
    let none = py.None().into_bound(py);
    let id = if p.id != b.id { PyString::new(py, &p.id).into_any() } else { none.clone() };
    let contorno = if !mesmo_pts(&p.contorno, &b.contorno) { tupla_pts(py, &p.contorno)?.into_any() } else { none.clone() };
    let mesmos_furos = p.furos.len() == b.furos.len() && p.furos.iter().zip(b.furos.iter()).all(|(x, y)| mesmo_pts(x, y));
    let furos = if !mesmos_furos {
        PyTuple::new(py, p.furos.iter().map(|f| tupla_pts(py, f)).collect::<PyResult<Vec<_>>>()?)?.into_any()
    } else {
        none.clone()
    };
    let z0 = if p.z0.to_bits() != b.z0.to_bits() { p.z0.into_pyobject(py)?.into_any() } else { none.clone() };
    let z1 = if p.z1.to_bits() != b.z1.to_bits() { p.z1.into_pyobject(py)?.into_any() } else { none.clone() };
    let emendas = match &p.emendas {
        Some(v) => {
            let itens: Vec<Bound<'py, PyTuple>> = v
                .iter()
                .map(|&(a, l, c)| PyTuple::new(py, [a.into_pyobject(py)?.into_any(), l.into_pyobject(py)?.into_any(),
                                                    PyString::new(py, if c == 0 { "z0" } else { "z1" }).into_any()]))
                .collect::<PyResult<_>>()?;
            PyFrozenSet::new(py, &itens)?.into_any()
        }
        None => none.clone(),
    };
    let perto = match &p.perto3d {
        Some(v) => PyList::new(py, v)?.into_any(),
        None => none.clone(),
    };
    PyTuple::new(py, [p.o.into_pyobject(py)?.into_any(), id, contorno, furos, z0, z1, emendas, perto])
}

/// IU.F163: o recorte da edição da vista 3D (`encontros._recortar_encontros(prismas, somente)`), sem a trava do
/// Python. Devolve `None` (a referência em Python faz a conta) ou `(peças, todos)`: `peças` = [(elemento, [peça])]
/// na ordem da referência, cada peça como em `peca_py`; `todos` = {índice: (origem, id, contorno)} dos prismas de
/// `todos` citados nos cortadores 3D (o Python monta só esses).
#[pyfunction]
pub fn recortar_edicao<'py>(py: Python<'py>, prismas: &Bound<'py, PyAny>, somente: &Bound<'py, PyAny>)
                            -> PyResult<Option<Bound<'py, PyTuple>>> {
    let Ok(tupla) = prismas.cast::<PyTuple>() else { return Ok(None) };
    // prisma que o núcleo não sabe ler: a referência decide
    let Ok((enderecos, resumos)) = ler_prismas(tupla) else { return Ok(None) };
    let mut ids: FxConj<u32> = FxConj::default();
    let conjunto = match somente.cast::<PySet>() {
        Ok(s) => s.iter().collect::<Vec<_>>(),
        Err(_) => somente.try_iter()?.collect::<PyResult<Vec<_>>>()?,
    };
    {
        let mut g = NOMES.lock().unwrap_or_else(|e| e.into_inner());
        let nomes = g.get_or_insert_with(HashMap::new);
        for x in conjunto {
            let Ok(s) = x.cast::<PyString>() else { return Ok(None) };
            let s = s.to_cow()?;
            // id que nenhum prisma lido tem: número novo (não casa com nenhum)
            ids.insert(numero(nomes, &s));
        }
    }
    let r = py.detach(|| recortar_edicao_cru(&enderecos, &resumos, &ids));
    let Ok(saida) = r else { return Ok(None) };
    let mut citados: Vec<usize> = Vec::new();
    let pecas = PyList::empty(py);
    for (elemento, lista) in &saida.pecas {
        let l = PyList::empty(py);
        for p in lista {
            if let Some(v) = &p.perto3d {
                citados.extend(v);
            }
            l.append(peca_py(py, p)?)?;
        }
        pecas.append((elemento.as_str(), l))?;
    }
    let todos = PyDict::new(py);
    citados.sort_unstable();
    citados.dedup();
    for i in citados {
        let q = &saida.todos[i];
        let none = py.None().into_bound(py);
        let id = if q.id != q.b.id { PyString::new(py, &q.id).into_any() } else { none.clone() };
        let contorno = if !mesmo_pts(&q.contorno, &q.b.contorno) { tupla_pts(py, &q.contorno)?.into_any() } else { none };
        todos.set_item(i, (q.o, id, contorno))?;
    }
    Ok(Some(PyTuple::new(py, [pecas.into_any(), todos.into_any()])?))
}

/// `sum(...)` do Python portado (exposto para o teste de igualdade).
#[pyfunction]
pub fn soma_python(valores: Vec<f64>) -> f64 {
    soma_py(valores.into_iter())
}

/// `round(x, n)` do Python portado (exposto para o teste de igualdade).
#[pyfunction]
pub fn arredondar_python(x: f64, n: usize) -> f64 {
    arredondar(x, n)
}
