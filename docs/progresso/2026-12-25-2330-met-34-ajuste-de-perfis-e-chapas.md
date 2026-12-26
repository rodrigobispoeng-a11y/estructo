## 25/12/2026 — MET.34: ajuste de perfis e chapas

**Pedido do Eng. Rodrigo (25/12/2026):** ferramentas para ajuste de perfis e chapas como no Advance Steel: estender, recortar no encontro com outro perfil, enrijecedor com base na
UCS, copiar com ajuste, copiar e espelhar. A cópia de ligações com mestre e escravas é da MET.29e.

**O que mudou**
- Barra «Ajuste» na vista de trabalho, no plano e no 3D, com um painel por ferramenta, prévia no desenho e um Ctrl+Z por comando.
- **Estender:** a ponta do perfil ou o lado da chapa vai até outra peça, até o plano do SCU ou por uma distância, com folga. O que passa é aparado. Várias peças de uma vez pela
  janela no 3D. A linha do pórtico não muda.
- **Recorte no encontro:** reto, com recorte das mesas quando precisa, ou meia esquadria. É uma ligação associativa: refaz-se quando uma das peças muda.
- **SCU:** na peça, por três pontos, no plano da vista ou do edifício; gira e desloca nos próprios eixos. **Enrijecedor no SCU**, também inclinado nas duas direções.
- **Copiar** por distância ou dois pontos, também na altura, com chapas, parafusos, soldas e ligações. **Copiar com ajuste** leva o detalhe a perfis de outra seção e comprimento.
- **Espelhar** por dois pontos ou por um plano do SCU, com a opção de apagar as originais. O U espelhado abria para o lado errado; corrigido (D-3461).
- A ponta fora do esquadro aparece no 3D, na fabricação e na prancha da peça.
- Comandos da IA: `estender_perfis`, `recortar_no_encontro`, `enrijecer_no_plano`, `copiar_pecas_de_aco`, `copiar_com_ajuste` e `espelhar_pecas_de_aco`.

**Testes:** `tests/test_ajuste_de_pecas_met34.py` e `tests/test_recorte_no_encontro_met34.py` (geometria à mão com as medidas do catálogo) e `tests/test_ajuste_na_tela_met34.py`.

**Pendências:** boca de lobo do tubo (D-3460); cópia polar e girar em 3D das peças de aço.

- VALIDADO por Eng. Rodrigo em 25/12/2026 (20h00, Cuiabá): ok visual nas seis capturas da barra «Ajuste».
