## 13/12/2026 — Editor de folhas com as cores e espessuras do PDF

Pedido do Eng. Rodrigo (13/12/2026 00h11 Cuiabá): «na edição das folhas, os desenhos devem apresentar a mesma cor e
espessura de linhas de como irá sair no PDF».

- `saida_folha.regra_da_impressao` / `_FundoReportLab.cor_e_largura`: a regra de cor e pena impressa do PDF, sem canvas.
- `desenho_vista.grupo_do_documento(escala=, cinzas=)`: a tela da folha usa essa regra; pena em mm de papel × escala,
  não cosmética (engrossa com o zoom, como o papel); preenchimentos sem contorno, na cor do PDF.
- `VistaFolha`: passa a escala da vista e os cinzas das plantas/cortes (como `exportar_pdf`); cache pela escala.
- Teste `tests/test_folha_tela_igual_pdf_13_12.py` (oráculo à mão: ferro 0,40 mm, linha comum 0,20 mm, cota da planta).
- Textos na Romans, como no PDF («sim, mesma fonte», 00h19): a fonte do PDF registrada no ezdxf ao desenhar a folha.
- Planta de locação (00h20–00h21): eixos traço-ponto na tela (o $LTSCALE 500 da planta virava traços 10× maiores, como
  linha cheia; agora os padrões no papel como no PDF, `desenho_vista._padroes_no_papel`); contorno de fôrma de
  sapatas/blocos mais fino (Bloco.contorno no estado «formas»: nível 2 → 3, 0,35 → 0,25 mm).
- Hachura de concreto das sapatas e blocos (00h34): pena 0,15 mm (parte nova Bloco.concreto, nível 13 = 0,15 mm,
  camada BLOCO-CONCRETO) e agregado graúdo (pedras de 4–5 lados), triângulos médios e miúdos e grãos de areia
  (`hachura_concreto.marcas_variadas`).
