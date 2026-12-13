## 13/12/2026 — PG.R4 (M12) Chamadas longas do núcleo Rust soltam a trava do Python (GIL)

Item M12 do 2º diagnóstico de desempenho (`privado/DESEMPENHO/RANKING-DESEMPENHO-2026-12-12.md`, A.6). O núcleo
(`nucleo/`, PyO3) não soltava a trava do Python em nenhuma função: uma conta longa nele parava todas as outras linhas.

O que mudou:
- `soltar` (nucleo/src/lib.rs) roda a conta sem a trava (`Python::detach`) quando o trabalho estimado passa do limite
  da linha: numa linha de fundo a partir de ~20 mil passos (abaixo disso soltar e pegar de volta custa mais que a conta
  e faz as linhas de fundo se revezarem à toa); na linha principal (a da tela, `threading.main_thread()`) só a partir de
  ~5 milhões de passos, porque quem solta pode esperar até o intervalo de troca do Python (5 ms) para pegar a trava de
  volta.
- Soltam: `ponto_no_poligono_lote`, `Regiao.dentro_lote`, `fora` (pelo tamanho); `SecaoNucleo.esforcos`, `newton`,
  `resultantes`, `resultantes_varios` e `LeiNucleo.curvatura`, `curvatura_fria`, `curvaturas` (pelos passos da
  integração da seção); `BarraNucleo.analisar` e `EluNucleo.aproveitamentos` sempre (contas de milissegundos).
- Barra e ELU chamam a referência em Python em casos raros: agora pegam a trava só durante a chamada
  (`Python::attach`). As memórias do núcleo (`Mutex`) só são tomadas sem a trava do Python e nunca seguradas numa
  chamada ao Python que possa esperar outra linha segurando a trava: sem impasse entre as duas travas.
- A conta é a mesma função (`…_cru`), só a chamada muda: resultado igual bit a bit.

Medidas (nuvem, 4 CPUs):
- OBRA-3 R02, global com 3 processos (`privado/PG-RAPIDO/obra.py`): main 168 (com compilação ao lado), 176 e 174 s;
  com o PG.R4 165 e 169 s. Resultado idêntico nas cinco rodadas (o texto do resultado, tirando os `hash_origem`, que
  mudam de rodada a rodada também na main).
- OBRA-7 (BOTANIQUE), abrir + modelador com o 3D (`privado/DESEMPENHO/m11/abrir2.py`, 3 rodadas alternadas): soma dos
  bloqueios do modelador main 9,8 / 9,7 / 8,5 s, PG.R4 9,7 / 8,6 / 8,4 s; igual dentro do ruído. Contando o tempo no
  núcleo por linha: as linhas de fundo do 3D passam só 0,02 s no Rust (514 `dentro_lote`, 273 `fora`, todos pequenos);
  o que disputa a trava com a tela é Python (malhas, sólidos, recorte, triangulação). Soltar a trava não muda a tela
  hoje; muda quando essas contas do 3D forem para o núcleo, que agora já roda em paralelo com a tela.

Testes: `tests/test_nucleo_gil_m12.py` (a linha principal continua batendo durante um `dentro_lote` longo numa linha de
fundo: falha na main, passa aqui; ELU em 4 linhas sobre o mesmo objeto igual ao Python, sem impasse). Suítes do job
«núcleo Rust» passam (núcleo × Python bit a bit).

Pendências: levar ao núcleo as contas do 3D em segundo plano (montar e colher malhas, sólidos, recorte das faces) para
o fundo andar em paralelo de verdade.
