## 06/12/2026 — LP.3c1: edição do perfil do cabo e traçado pelos critérios de Detalhamento

- `lajes/perfil_cabo.py` (novo, sem Qt):
  - `perfil_detalhado`: traçado pelos critérios de Detalhamento do TQS (reto de ancoragem tangente, %A/%B/%C, inflexão
    no momento nulo, curvatura mínima, vão sem M(+));
  - `pilares_na_rpu` e `apoios_internos`: apoios pela projeção dos pilares (ou pelo eixo);
  - comandos do grupo «Perfil do cabo»: excentricidade num ponto, faixa, escalar, parábola, transição, semi-parábola,
    espelhar, espaçamento máximo entre pontos, inserir/apagar ponto e copiar perfil.
- `modelo/protensao_lajes.py`: campo `perfil` da RPU (perfil editado); `elevacao_rpu.elevacao` usa o gravado enquanto o
  comprimento da RPU não muda e, com `detalhamento`, o traçado dos critérios.
- Critérios novos «lajes_prot_*»: reto_ativa, reto_passiva, reto_vao, semi_extremo, curvatura_minima, m_positivo,
  cordoalhas_por_cabo (RPU nova com 2), apoios, inflexao_momento_nulo; «inflexao» passa a ser o %C (25 %).
- Janela: o grupo «Perfil do cabo» em duas linhas; cada comando grava na RPU por `comandos.alterar` (Ctrl+Z desfaz);
  arrastar um ponto grava ao soltar; «Recalcular perfil» apaga o gravado.
- Hipóteses em D-1157 (próxima D-1158). Testes: `test_lajes_protendidas_perfil.py` (15, oráculo à mão) e 2 da tela.
- Capturas: lajes-protendidas/capturas-estructo/lp3c-*.png. Aguarda ok visual.
- Pendências: LP.3c2 (Detalhar todas, catálogo de perfis, editar diagramas, altura na RPU); decisão 6h × 8h tomada: 6h (NBR).
