## 25/12/2026 — VI.10e9 Armadura passiva das lajes protendidas na planta

- L201, L202, L203, L206 e L601 da OBRA-7 saem armadas com a passiva de cada RPU: positiva corrida nas nervuras em barras de até 12 m, complementar nas faixas
  maciças, negativa cruzada sobre os pilares, negativa das bordas e U na borda livre (D-3100). Antes saíam com a tarja «NÃO DETALHADA».
- Consumo: 3,3 a 8,1 kg/m² nas lajes grandes e 11,7 na L206 (6 m²).
- Memória, memorial, resumo, relatório e incêndio leem a laje protendida (uma linha por barra).
- Planta: arrumação dos textos com o mesmo resultado e menos contas (Térreo no modo rápido, 147 para 45 s; tipo completo, de mais de 600 para 87 s). A perna da
  faixa estreita que muda de lado vai junto com a barra (antes saía com pontos repetidos).
- Muda também na laje comum: na última arrumação, o ferro que não acha lugar melhor volta à posição que tinha; antes ficava na última opção testada. Algumas chamadas
  mudam de lugar ao regerar a planta.
- Avisos do cálculo na OBRA-7: RPU 14 em y = 14,70 m (L202 e L206) e L601 em x = 39,65 m não cabem com armadura simples e saem
  como «não atende»; RPU 7 e RPU 15 da L601 com x/d acima do limite; furos grandes sem reforço calculado.
- Revisão independente: seis correções nos negativos e nas emendas (pilar na divisa de duas RPUs, estação que não cabe, viga entre protendidas, viga de borda, emendas na
  mesma seção, pico fora da face).
- Testes: `tests/test_passiva_rpus_vi10e9.py` (contas manuais) e `tests/test_lajes_sem_armadura_motivo_d2919.py`.
- Pendência: VI.10e12.
