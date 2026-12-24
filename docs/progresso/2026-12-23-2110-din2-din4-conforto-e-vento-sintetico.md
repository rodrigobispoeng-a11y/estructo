## 23/12/2026 — DIN.2 e DIN.4: conforto perante o vento no Resumo estrutural e vento sintético

- **Resumo estrutural (Estados-limites de serviço):** com a análise dinâmica do vento ligada, tabelas de conforto (acelerações, limite de 9.6 e
  percepção), modos do edifício e vento com resposta dinâmica. Com ela desligada (padrão), a página não muda.
- **`estructo/cargas/vento_sintetico.py`:** método de Franco, 11 harmônicos, correlação linear ou exponencial, superposição modal, 20 sorteios (D-2762).
- **Critério novo:** `vento_sintetico` («não», «linear», «exponencial»); só acelerações, sem mexer nos esforços.
- **Medida:** modelo de cargas de 20 pavimentos: 0,189 e 0,076 m/s² pela norma; 0,060 e 0,022 m/s² no vento sintético linear.
- **Revisão independente:** o modo da direção acoplado com torção derrubava o vento sintético ou trocava o fundamental, e a massa modal omitia a
  rotação do piso; corrigidos e testados.
- **Testes:** `tests/test_vento_sintetico_din4.py` (pesos, correlação e um grau de liberdade à mão) e a página em `tests/test_vento_dinamico_din.py`.
- **Pendências:** ok visual da página; rodada no TQS (DIN.5).
