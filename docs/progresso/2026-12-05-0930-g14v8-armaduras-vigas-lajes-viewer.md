## 05/12/2026 — G14V.8 Armaduras de vigas e lajes no viewer

- Pedido do Eng. Rodrigo (05/12/2026): o viewer com as armaduras de vigas e lajes, como já trazia as dos outros
  elementos. As barras são as mesmas do 3D do editor (`colocacao.do_documento`) e do IFC com armaduras
  (`exportar_ifc.barras_do_edificio`).
- Causa: a viga era achada pelo NOME do documento, então só a 1ª «V1» do edifício recebia barras (o nome se repete de
  um pavimento para o outro); a planta de armação de lajes nunca era posicionada (nome «Tipo - Armadura positiva»
  não é elemento).
- Vigas: o documento leva `viga_id`; vale ele, e o nome só quando falta. A viga reta cujo detalhe passa do sólido
  mais que a folga (Reservatório V2: detalhe 5,5 m, sólido recortado 4,5 m, pilares largos) vai pelo eixo do modelo,
  como a viga de vários trechos (centros alinhados).
- Lajes (`_barras_das_lajes`): a planta já está em x, y do modelo com o topo das lajes em z = 0 (D-552); cada barra
  vai para a sua laje e sobe ao topo do sólido «Laje» dela em cada ocorrência (nervurada: topo da capa). Posição com
  a face («N1 positiva», «N1 negativa»), porque as duas plantas numeram a partir de N1. Detalhe sem planta de
  armação (mesa da nervurada) não tem barras próprias, sem aviso.
- Ficha do viewer: com repetições, a armadura diz «Total dos N pavimentos» (como o concreto).
- Edifício-exemplo com os detalhes de vigas e lajes gerados (só na nuvem, sem regerar o arquivo): 27 de 27 vigas e
  as lajes maciças/nervuradas com barras (antes: 0 de lajes e 7 de 27 vigas); +5 100 barras de laje.
- Testes: `tests/test_viewer_vigas_lajes_05_12.py` (4, oráculos à mão no cabeçalho de cada um).
- Capturas: `docs/capturas/G14V8-*.png`.
- Pendente: o edifício-exemplo do repositório não tem documentos de vigas e lajes (vêm do processamento global);
  regerar só quando o Rodrigo pedir. Treliçada (planta «montagem») não conferida no exemplo (não há).
