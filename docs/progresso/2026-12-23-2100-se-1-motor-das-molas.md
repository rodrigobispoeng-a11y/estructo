## 23/12/2026 — SE.1: motor da interação solo-estrutura

- Frente nova (pedido do Eng. Rodrigo): SISEs como o do TQS, com radier, radier estaqueado, blocos, sapatas e tubulão. Roteiro em
  `docs/roadmap/50-se.md` e levantamento em `docs/inventario/TQS-SISES.md`.
- `estructo/fundacoes/interacao/`: escolha das sondagens, CRV da fundação rasa por três caminhos, molas da estaca, do grupo e do
  tubulão nó a nó, CRH pelo NSPT, modelos de molas mínimas e máximas. Reusa Aoki e Lopes do FundaCalc, Steinbrenner do SapataCalc e
  a tabela de CRV do escritório; nenhuma tela nem o pórtico usam o motor ainda.
- Testes (`tests/test_interacao_solo_se1.py`): Terzaghi à mão, quadrado no semiespaço, ciclo de Iwamoto refeito no teste, barra
  discretizada que devolve o recalque, equilíbrio do grupo, tubulão à mão.
- Pendências: sem comparação com o TQS até a vez no notebook (SE.9). D-2790 a D-2793 abertas.
- Revisão independente reprovou a primeira versão, com quatro erros corrigidos antes do commit: estaca tracionada pelas vizinhas
  derrubava o recalque do bloco (agora lei unilateral contínua), fuste mais longo que a estaca encurtada na rocha, K30 da argila
  deslocado uma classe (rija vai de N 11 a 19) e estacas sobrepostas aceitas.
