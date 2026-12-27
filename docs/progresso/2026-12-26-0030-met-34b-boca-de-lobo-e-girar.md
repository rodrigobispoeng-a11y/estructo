## 26/12/2026 — MET.34b: boca de lobo do tubo, girar e copiar em volta de um eixo

Continuação da MET.34, sobre o #2454.

- **Boca de lobo:** «Recorte no encontro» põe a curva do tubo redondo na ponta do tubo que chega nele, redondo ou retangular, em qualquer ângulo e com folga. Sai
  no 3D, na fabricação e na prancha da peça, segue as peças quando elas mudam e se desliga no painel (D-3460).
- No nó em que os tubos chegam juntos ao banzo, cada um se corta nele, e não um no outro; para a sobreposta, escolhem-se só os dois. A cota da peça com uma ponta
  cortada diz «da ponta cortada ao eixo».
- **Girar:** gira as peças ou faz cópias em volta de um eixo: um ponto, dois pontos ou X, Y e Z do SCU. O ângulo é entre as cópias, total ou a volta inteira, com avanço ao
  longo do eixo (escada em caracol). Leva chapas, parafusos, soldas e ligações (D-3463).
- Comando da IA: `girar_pecas_de_aco`.

**Testes:** `tests/test_boca_de_lobo_met34b.py` (sela, coroa, bico e calcanhar à mão), `tests/test_girar_pecas_met34b.py` e `tests/test_ajuste_na_tela_met34.py`.

**Pendências:** MET.34c, gabarito 1:1 do corte e boca de lobo na viga do pavimento em tubo.

- VALIDADO por Eng. Rodrigo em 26/12/2026 (04h43, Cuiabá): ok visual nas seis capturas `docs/capturas/MET.34b-*.png`.
