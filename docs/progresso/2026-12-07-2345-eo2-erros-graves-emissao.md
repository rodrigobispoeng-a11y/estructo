## 07/12/2026 — EO.2 erros graves da emissão de obra real (OBRA-3)

Item: EO.2 (fila da EO.1, cartão «Corrigir todos, em sequência» do Eng. Rodrigo). Ramo empilhado no #1087 com o #1094.

O que mudou:
1. Planta de fôrmas/locação em 1:75: não era objeto invisível; a planta do Térreo tem mesmo 21 m (23,6 m com as
   cotas) e o que tirava a altura era a faixa reservada dos detalhes típicos no pé da folha, vazia. Quando a planta só
   cabe na escala da vista sem essa faixa, a folha marca `planta_no_pe` e a faixa sai (detalhes típicos ao lado).
2. UUID no título dos pilares P12, P20, P25: era o nome do nível do topo do último lance (o pilar morre abaixo do
   nível do ático); `armacao_modelo._nivel` cai para o nome da planta do lance.
3. Pilares sem DWG nativo (folhas 009–011): o desenho do DXF do TQS fica só dentro do quadro do pilar
   (`reserva_dxf.moldura_do_titulo`), sem carimbo do cliente, tabela e quadros vizinhos.
4. Tarja das lajes recusadas: a recusa por alcance do detalhamento automático (contorno não retangular, borda
   livre) leva «NÃO DETALHADA»; «IMPOSSÍVEL DIMENSIONAR» fica para a recusa de cálculo (D-1330, decidida).
5. Planta de locação com as notas e a simbologia do template (a 000-LOCAÇÃO tem as mesmas da 000-FÔRMAS; D-1301).
6. Categoria «Cortes do edifício» no Gerar detalhamento (`desenho/cortes_edificio.py`, D-1331).

Testes: tests/test_eo2_emissao_obra_real.py (oráculos à mão no próprio teste).
Pendências: ok visual do Eng. Rodrigo nas capturas; lajes não retangulares e de borda livre (L.7c) ainda sem
detalhamento automático.
