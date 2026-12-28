## 27/12/2026 — MET.25t: viga recortada na curva do pilar de tubo redondo

Pedido do Eng. Rodrigo: a viga soldada no tubo redondo devia ser recortada contornando o tubo. Saía plana, com um vão entre a mesa e o tubo.

- A boca de lobo dos tubos passou a valer para as vigas I, H, U e Ue. O corte reto fica na ponta da mesa, a parte mais comprida, e o resto anda até o cilindro. Na W 310 × 38,7 em TC 273, o fundo do recorte é de 28 mm.
- Vale na macro «Viga soldada» e no «Encontro». Fica plana, com aviso, a viga mais larga que o tubo, a girada em relação a ele, a que chega em tubo deitado, a de altura variável e a curva.
- 3D, peso, prancha (vista da mesa com «RECORTE NA CURVA DO TUBO», raio e fundo) e arquivo de CNC seguem a curva. Os cordões da solda também; a conta continua no plano que tangencia o tubo, a favor da segurança (D-4008).
- «Gerar detalhamento» parava com divisão por zero quando havia chapa de topo entre duas barras: corrigido.

Contém o #2822 (MET.34d), que mexe na mesma boca de lobo.

Pendências: detalhe típico da chapa de topo entre barras; mísula no tubo redondo; chapas de ligação nas mesas (MET.25u).

Testes: `tests/test_recorte_da_viga_na_curva_met25s.py` (raio, volume à mão, solda, prancha, CNC). Capturas: `tools/bench/capturar_met25s.py`.
