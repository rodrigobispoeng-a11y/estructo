//! VE.26 (22/12/2026): contas elemento a elemento repartidas entre os núcleos do processador. Cada elemento da saída só
//! depende das entradas, então a repartição não muda nenhum bit do resultado.

/// Elementos por linha de execução, no mínimo: abaixo disso, começar a linha custa mais que a conta.
const MINIMO_POR_LINHA: usize = 16_384;

/// Em quantas partes repartir `n` elementos: até 8, um núcleo a menos que os do processador (fica para a tela).
pub fn partes(n: usize) -> usize {
    let max = n / MINIMO_POR_LINHA;
    if max <= 1 {
        return 1;
    }
    std::thread::available_parallelism().map_or(1, |x| x.get()).saturating_sub(1).clamp(1, 8).min(max)
}

/// `f(início, a, b)` em pedaços seguidos de duas saídas com `la` e `lb` posições por elemento (n elementos). Os pedaços
/// ficam numa fila e cada linha (a que chama também) pega o próximo ao acabar o seu: um núcleo ocupado com outro programa
/// não atrasa os demais, e se o sistema negar uma linha nova as que há fazem tudo. Devolve se todos deram certo.
pub fn repartir2<A: Send, B: Send, F>(n: usize, a: &mut [A], la: usize, b: &mut [B], lb: usize, f: F) -> bool
where
    F: Fn(usize, &mut [A], &mut [B]) -> bool + Sync,
{
    repartir2_em(partes(n), n, a, la, b, lb, f)
}

fn repartir2_em<A: Send, B: Send, F>(p: usize, n: usize, a: &mut [A], la: usize, b: &mut [B], lb: usize, f: F) -> bool
where
    F: Fn(usize, &mut [A], &mut [B]) -> bool + Sync,
{
    assert!(a.len() == n * la && b.len() == n * lb);
    if p <= 1 {
        return f(0, a, b);
    }
    let passo = n.div_ceil(2 * p).max(1);
    let (mut a, mut b) = (a, b);
    let mut pedacos = Vec::with_capacity(2 * p);
    let mut i = 0;
    while i < n {
        let q = passo.min(n - i);
        let (ai, ar) = a.split_at_mut(q * la);
        let (bi, br) = b.split_at_mut(q * lb);
        (a, b) = (ar, br);
        pedacos.push((i, ai, bi));
        i += q;
    }
    let fila = std::sync::Mutex::new(pedacos);
    let certo = std::sync::atomic::AtomicBool::new(true);
    let trabalhar = || loop {
        let proximo = fila.lock().unwrap().pop();       // (a trava da fila solta antes da conta)
        let Some((i, ai, bi)) = proximo else { break };
        if !f(i, ai, bi) {
            certo.store(false, std::sync::atomic::Ordering::Relaxed);
        }
    };
    std::thread::scope(|escopo| {
        for _ in 1..p {
            if std::thread::Builder::new().spawn_scoped(escopo, &trabalhar).is_err() {
                break;
            }
        }
        trabalhar();
    });
    certo.into_inner()
}

/// Como `repartir`, com o `trabalho` total em passos de ~1–2 ns no lugar do número de elementos, que aqui custam muito.
pub fn repartir_trabalho<A: Send, F: Fn(usize, &mut [A]) -> bool + Sync>(trabalho: usize, n: usize, a: &mut [A], la: usize, f: F) -> bool {
    let mut nada: [u8; 0] = [];
    repartir2_em(partes(trabalho).min(n), n, a, la, &mut nada, 0, |i, a, _b| f(i, a))
}

/// Como `repartir2`, com uma saída só.
pub fn repartir<A: Send, F: Fn(usize, &mut [A]) -> bool + Sync>(n: usize, a: &mut [A], la: usize, f: F) -> bool {
    let mut nada: [u8; 0] = [];
    repartir2(n, a, la, &mut nada, 0, |i, a, _b| f(i, a))
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn todos_os_elementos_uma_vez() {
        for (n, p) in [(0, 4), (1, 1), (1, 4), (5, 8), (16_384, 3), (100_003, 8), (300_001, 7)] {
            let (mut a, mut b) = (vec![0u32; 3 * n], vec![0u64; n]);
            assert!(repartir2_em(p, n, &mut a, 3, &mut b, 1, |i0, a, b| {
                for (k, (x, y)) in a.chunks_exact_mut(3).zip(b.iter_mut()).enumerate() {
                    x.iter_mut().for_each(|v| *v += (i0 + k) as u32);
                    *y += (i0 + k) as u64;
                }
                true
            }));
            assert!(n == 0 || !repartir2_em(p, n, &mut [0u8; 0], 0, &mut [0u8; 0], 0, |i0, _, _| i0 > 0));
            assert!((0..n).all(|i| a[3 * i] == i as u32 && a[3 * i + 2] == i as u32 && b[i] == i as u64));
        }
    }
}
