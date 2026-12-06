## 06/12/2026 — LP.3b1: modo Tensões da elevação da RPU

- `ElevacaoRpu.tensoes(s, m)` (σsup, σinf em MPa, tração positiva, pelo Mcab e por Wi/Ws por metro) e
  `tensao_media(s)` (Pinf/S do painel); `limites_de_tensao(finalidade, fck)` e `fctk_inf(fck)` (hipótese D-1154).
- Vista: Elevação › Visualizar › Tensões, com fibras sup. em cima, perfil no meio e fibras inf. embaixo, como o EAGLPRO.
  Linhas tracejadas no zero e nos limites. A curva fica verde dentro dos limites e vermelha fora. Linhas de valores com s,
  σsup e σinf. O painel traz fck, fctk,inf, os limites e Pinf/S mínima, máxima e média. Aviso de limite excedido.
- Testes: tensões à mão (biapoiada h = 20 cm, e = −5 cm), limites por finalidade, modo Tensões no editor.
- Pendências da LP.3b: Perdas (atrito, acomodação, alongamento), Armaduras (As passiva) e Fissuração (wk).

Ajustes do Eng. Rodrigo (06/12/2026, 03h24–03h26 UTC):
- Critérios configuráveis na Central, grupo «Lajes: protensão» (`lajes_prot_*`): compressão em serviço, tração na QP e
  na frequente («Nula», «fctk,inf», «1,5·fctk,inf», «Sem verificação»), μ, k, acomodação, Ep e inflexão. Os padrões
  são os do TQS, lidos no PRJ-0000.INL do EST-LAJE-PROT (só leitura): QP 0,6·fck/0 e frequente 0,6·fck/1,5·fctk,inf.
- Variações de altura: as tensões e o Mcab usam A, CG, Wi e Ws do próprio trecho. A excentricidade é medida do CG local,
  e o Mcab salta P·ΔCG na mudança (teste à mão dos dois lados, com e sem rebaixo). No trecho sem laje no corte (viga
  entre lajes) vale a laje vizinha mais fina. O perfil fica dentro dos limites da seção em todas as estações
  (`cabo_dentro_dos_limites`, com aviso): antes, o cabo passava abaixo da laje mais fina. O momento concentrado
  P·ΔCG na estrutura (hiperestático) fica para a LP.4.
- Gráficos das fibras com a faixa entre o menor e o maior valor (curva e limites) ocupando toda a altura do quadro.
- Modo Perdas (`perdas_da_rpu`, D-1155): força na largura da RPU depois do atrito, em t = 0 e em t = ∞, alongamento e
  alcance da acomodação; aviso quando a perda imediata passa da estimada.

Critérios do TQS (capturas do Eng. Rodrigo, 06/12/2026 03h42–03h44 UTC): os limites de tensão viraram multiplicadores
numéricos como no TQS (`lajes_prot_compressao_qp/_freq` × fck, `lajes_prot_tracao_qp/_freq` × fctk,inf), mais ato da
protensão, γ do hiperestático, wk,lim, ηb, espaçamentos entre cabos (usados no número de cabos) e momento de projeto
(positivo máximo e negativo médio, `momentos_de_projeto`, usados nas tensões e no número de cabos). D-1154 e D-1155
confirmadas na parte de materiais e ELS.
