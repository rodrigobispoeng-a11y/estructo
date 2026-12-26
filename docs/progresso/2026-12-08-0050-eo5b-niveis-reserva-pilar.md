## 08/12/2026 — EO.5b Níveis e título dos pilares que entram pela reserva do DXF do TQS

- Item: EO.5b (thread «Tirar o «1o Andar» dos pilares vindos do DXF do TQS», fatia da EO.5). D-1353 hipótese.
- Causa: o DXF R00 da prancha de pilares do TQS escreve os níveis com os títulos antigos dos pavimentos («1o Andar»,
  «Cobertura», «TOPO_FUN», camada INDICACAO) e a reserva copiava o texto; a entrega R01 escreve «SUPERIOR», «COBERTURA».
- O que mudou:
  - `tqs/reserva_dxf.renomear_niveis_do_pilar`: no Detalhar (`documento_do_elemento`), os textos de nível da reserva do
    pilar recebem o nome do nível do modelo (`pilar_desenho.rotulo_do_nivel`, o critério do detalhe nativo); casamento
    pela ordem com `niveis_do_pilar` (lance contínuo de `travamento_pilar.grupos_de_trechos`), aviso no que sobrar.
    Vale para projetos já importados (a troca é feita ao detalhar).
  - `tqs/reserva_dxf.so_o_elemento`: grupo de iguais do TQS sai com o nome do pilar no título e sem «2X».
  - `desenho/montagem._tem_aco`: a reserva com tabela declarada conta como desenho com aço; a montagem guarda a coluna da
    relação e confere que a relação não cobre outra vista (na OBRA-3 a relação dupla cobria o P25 na folha 008).
- Conferência na OBRA-3 (material privado, privado/OBRA3-EMISSAO/eo5b): nenhum «1o Andar»/«Cobertura»/«TOPO_FUN» nas
  folhas de pilares; P102 e P110 com o próprio título; capturas lado a lado com a entrega.
- Testes: `tests/test_reserva_niveis_pilar_eo5b.py` (casos montados à mão: 3 e 4 níveis, contagem diferente, grupo de
  iguais, reserva com aço na montagem).
- Carimbo do TQS nos recortes (P303 da main levava LOCAL, PROPRIETÁRIO, AUTOR, FOLHA): sai com o recorte pelo quadro do
  pilar do #1095 (EO.2, `moldura_do_titulo`); conferido na emissão desta fatia com o #1095 junto (nenhum texto de carimbo
  nas reservas dos pilares).
- Pendências: o pacote do TQS da OBRA-3 é R00 (a entrega é R01): diferenças de armadura entre os dois não são desta fatia.
- Revisão do coordenador (08/12 01h UTC): o P902 ia sozinho para uma 4ª folha de pilares. Causa: a relação do aço enchia
  as três folhas porque o quadro de OBSERVAÇÕES ocupa o pé da coluna dela; a entrega da OBRA-3 só tem esse quadro nas
  pranchas de fundações e de lajes (não nas de pilares e vigas). Critérios `observacoes_pilares` e `observacoes_vigas`
  (desligados) e `folha.com_observacoes`. OBRA-3: 42 pilares em 3 folhas (006 P1–P10, P30x, P90x; 007 P11–P20; 008
  P21–P26, P101–P110), vigas do Térreo em 2 folhas como a entrega (antes 3), 33 folhas no total, nenhum conflito.
