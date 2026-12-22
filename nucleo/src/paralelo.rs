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

/// `f(início, a, b)` em pedaços seguidos de duas saídas com `la` e `lb` posições por elemento (n elementos), cada pedaço
/// numa linha (o 1º na que chama). Devolve se todos os pedaços deram certo.
pub fn repartir2<A: Send, B: Send, F>(n: usize, a: &mut [A], la: usize, b: &mut [B], lb: usize, f: F) -> bool
where
    F: Fn(usize, &mut [A], &mut [B]) -> bool + Sync,
{
    assert!(a.len() == n * la && b.len() == n * lb);
    let p = partes(n);
    if p <= 1 {
        return f(0, a, b);
    }
    let passo = n.div_ceil(p);
    let (a0, mut a) = a.split_at_mut(passo * la);
    let (b0, mut b) = b.split_at_mut(passo * lb);
    std::thread::scope(|escopo| {
        let f = &f;
        let mut tarefas = Vec::with_capacity(p - 1);
        let mut i = passo;
        while i < n {
            let q = passo.min(n - i);
            let (ai, ar) = std::mem::take(&mut a).split_at_mut(q * la);
            let (bi, br) = std::mem::take(&mut b).split_at_mut(q * lb);
            (a, b) = (ar, br);
            tarefas.push(escopo.spawn(move || f(i, ai, bi)));
            i += q;
        }
        let mut certo = f(0, a0, b0);
        for t in tarefas {
            certo &= t.join().unwrap_or(false);
        }
        certo
    })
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
        for n in [0, 1, 5, 16_384, 40_000, 100_003, 300_001] {
            let (mut a, mut b) = (vec![0u32; 3 * n], vec![0u64; n]);
            assert!(repartir2(n, &mut a, 3, &mut b, 1, |i0, a, b| {
                for (k, (x, y)) in a.chunks_exact_mut(3).zip(b.iter_mut()).enumerate() {
                    x.iter_mut().for_each(|v| *v += (i0 + k) as u32);
                    *y += (i0 + k) as u64;
                }
                true
            }));
            assert!((0..n).all(|i| a[3 * i] == i as u32 && a[3 * i + 2] == i as u32 && b[i] == i as u64));
        }
    }
}
