## 07/12/2026 — LP.8b Colisão dos cabos das lajes protendidas com a armadura passiva

Item: LP.8b (frente «Lajes protendidas», thread «Fazer a LP.8b das lajes protendidas»).

O que mudou:
- `estructo/lajes/colisao_passiva.py`: a passiva gravada do pavimento no mundo (plantas positiva e negativa das lajes,
  com o negativo e as barras de baixo sobre o pilar, e as peças dos detalhes de punção), o choque de cada cordoalha
  com ela (C1 com a capa de 15 mm) e a correção proposta (abaixar, levantar, passar do outro lado da barra ou desviar
  em planta, com a altura nova contra o cobrimento do cabo), agrupada por cabo × posição.
- `aplicacoes/puncao_desenho.geometria_3d`: pernas e porta-estribos do CalcPunc no mundo, gravados no detalhe.
- `colisao/propostas.SessaoColisao.foco`: só os itens que tocam as barras do foco.
- Vista espacial (editor de lajes protendidas): mostra a passiva do pavimento com os cabos; o pior choque e a
  correção no rodapé.
- Central de avisos: frente «lajes protendidas», um erro por cabo × posição (`avisos.FRENTES_DO_MODELO`).
- D-1270 (hipóteses). Testes: `tests/test_lajes_protendidas_colisao_passiva.py` (oráculos à mão) e o editor.

Capturas: `docs/capturas/lp8b-vista-espacial-passiva.png` (pavimento inteiro) e `lp8b-choques-perto.png` (concreto
oculto, perfil reto a 3,5 cm para provocar o choque com o positivo; marcas vermelhas = choques). O EAGLPRO do TQS não
tem verificação equivalente (só interferência entre cabos), então não há lado a lado com o TQS.

Pendências: ok visual do Eng. Rodrigo; conferir a preferência do escritório pela passiva por cima do cabo no apoio.
