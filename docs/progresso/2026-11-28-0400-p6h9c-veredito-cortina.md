## 28/11/2026 — P.6h9c: veredito da cortina (passa ou não)

- Pedido do Eng. Rodrigo: «uma informação mais clara se a cortina passa ou não». Opção recomendada no cartão:
  veredito, aba de verificações e planta, escolhida pelo Eng. Rodrigo.
- `cortinas/visualizador.verificacoes`/`veredito`: as verificações do motor (geotecnia e estrutura de cada trecho)
  agrupadas (Geotecnia, Tirantes, Estacas, Viga de coroamento, Vedação), com a fase e o aproveitamento
  (solicitação/capacidade pelo «≤?»/«≥?» do motor; sem sentido conhecido, nenhum). NÃO PASSA com qualquer «Não
  atende»; PASSA COM RESSALVAS com aviso ou «Não verificado»; PASSA no resto.
- Telas (`janelas/veredito_cortina.py`): faixa do veredito na janela de análise e na de cálculo; aba «Verificações»
  (clique leva à fase); painel «Situação (passa?)»; na planta, a cortina que não passa leva o círculo com «!» da
  consistência no meio (pedido do Eng. Rodrigo; a cortina não fica vermelha), só na tela, fora do DXF. O veredito vale enquanto a cortina não muda desde o cálculo.
- Texto do motor convertido na borda para tf (perfil TQS).
- C12 não passa: arrancamento do tirante T2 (115 %) e armadura mínima da face lateral da viga (101 %), oráculos à mão
  no teste.
- Capturas: `docs/capturas/P.6h9c-veredito-*.png`.
