## 26/12/2026 — AS.9u3: torção que o contorno do vão causa no apoio

- As ligações do contorno dos vãos da cobertura passam a segurar o giro da terça ou do barrote em que chegam: a cantoneira e os parafusos são verificados também com o momento até o centro de torção do apoio (D-4041).
- Quando nenhuma espessura de chapa aguenta, a torção vai para a verificação do apoio, na linha «Torção com flexão», com a torção do barrote nas pontas dele e na terça.
- A ligação sem cálculo deixa uma nota na peça que a apoia. O barrote passa a ser verificado também com a sucção local do vento. A cantoneira ganha a verificação «Flexão da alma da peça».

Testes: `tests/test_torcao_dos_vaos_as9u3.py`.

Obras já processadas: processe de novo as «Estruturas metálicas» nos edifícios com abertura na cobertura.

Pendências: a cantoneira no 3D, na prancha e na lista (AS.9u4); a torção que o requadro do piso causa na viga.
