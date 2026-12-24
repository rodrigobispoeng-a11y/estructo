## 24/12/2026 — AUD: a memória do bloco sobre estacas escrevia «NÃO ATENDE» sem haver falha

Achado da leitura a fundo de blocos (auditoria do código). Só o texto da memória de cálculo muda; o dimensionamento, o detalhe e a
Central de avisos já estavam certos.

- Biela: a escora horizontal entre estacas (D-480, grade com mais de 4 estacas, pentágono e hexágono) entrava na conferência da
  inclinação, com θ = 0. Agora fica fora, como já ficava no BLO-10. Caso rodado: bloco 2 × 3 rígido, sem falha na Central, saía com
  «tg θ = 0,000 < 0,570».
- Tirante: a faixa em duas camadas são duas peças, e a memória usava a área de uma só. Agora soma as camadas.
- Tirante: a maior força do bloco era comparada com a faixa mais fraca, mesmo de outra linha de estacas. Agora cada tirante é comparado
  com a faixa da linha dele e governa a maior relação As,nec/As,ef.
- Tirante inclinado em planta (base dos arranques, D-2072; lados do polígono): saía somado a x ou y pela maior componente. Agora tem
  linha própria.

Teste: `tests/test_memoria_bloco_faixa_e_escora_aud.py`, com a conta à mão (quatro dos cinco testes falham no código anterior; o quinto
garante que a falta real de aço continua apontada).

Nada a recalcular. Reemitir só as memórias de blocos que saíram com «NÃO ATENDE» em «Inclinação da biela» ou «Tirante em x/y» sem erro
correspondente na Central.
