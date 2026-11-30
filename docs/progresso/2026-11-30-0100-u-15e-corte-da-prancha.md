## 30/11/2026 — U.15e corte do memorial igual ao da prancha

- Pedido do Eng. Rodrigo (30/11/2026 20h35 Cuiabá, ao ver o corte desenhado à parte): «não gostei do corte esquemático;
  que o desenho dele [seja] idêntico ao que é enviado à prancha». Substitui o traçado próprio da entrada anterior
  (`2026-11-30-0030-u-15e-corte-esquematico.md`), que foi retirado (`corte_esquematico`, `Figura.extensao` e a âncora
  «esquerda»).
- O que mudou:
  - `memoria.Desenho`: bloco com o DXF do desenho como ele entra na folha (texto comprimido, mm do modelo), a escala da
    folha e o texto mínimo impresso.
  - `memorial_descritivo.corte_da_prancha`: o DXF que a tela passa (o mesmo `exportar_dxf` do corte da folha de fôrmas,
    sem pavimento destacado) ou, só com o domínio, o corte guardado num documento do edifício e a escala da vista dele.
  - `memorial_pdf._desenho`: desenha pelo mesmo caminho do PDF da folha (`saida_folha.desenhar_no_canvas`, tirado de
    `_desenhar_pdf`; `saida_folha.no_papel`, tirado de `exportar_pdf_documento`), com a fonte Romans e as espessuras da
    folha. Escala (`escala_no_memorial`): a da folha, se cabe em 170 × 200 mm; senão a regra da folha (menor texto ≥
    `texto_minimo_corte`); senão a menor que cabe.
  - Janela: `_processamentos_do_memorial` passa `"corte"` (função que faz o DXF na hora do PDF); `emitir` o entrega a
    `gerar_pdf(corte=...)`.
- Testes: `tests/test_memorial_u15e_corte.py` (7): entidades do DXF do memorial = as do DXF da folha, uma a uma; corte
  guardado e escala da vista; escala no memorial com três casos à mão; PDF; janela.
- Capturas: `/mnt/project-files/estructo/memorial/u15e/` (memorial × PDF do corte da folha).
- Pendência: ok visual do Eng. Rodrigo (RV-843).
