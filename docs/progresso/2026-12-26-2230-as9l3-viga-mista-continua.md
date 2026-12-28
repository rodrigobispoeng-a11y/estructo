## 26/12/2026 — AS.9l3: viga mista contínua ou de ponta rígida

**O que mudou**
- A viga com pinos sob o steel deck que tem momento nas pontas deixa de ser verificada só com o perfil: a laje conta no trecho de momento positivo e o perfil responde sozinho no
  apoio (NBR 8800:2024, L.1.1.2 d; D-4126).
- O momento do vão e a flecha cobrem o que a laje puxa dos apoios. A viga cujo momento muda de sinal na ponta com o vento e a contínua apoiada em outra viga continuam só
  com o perfil (D-4127). O relatório pede as barras da laje sobre os apoios (D-4128).
- Duas verificações novas: «Momento no apoio na concretagem» e «Tensão no perfil em serviço, no apoio».

**Reprocessar:** as obras com «viga mista» ligada em que as vigas são contínuas sobre pilares ou rígidas neles. As biapoiadas só mudam com sucção de vento: o Cb do perfil passa a ser o da 5.4.2.4.

**Testes:** `tests/test_viga_mista_continua_as9l3.py`, com contas à mão e pórticos resolvidos inteiros por elementos de barra.

**Revisão:** duas rodadas independentes acharam o momento do vão abaixo do verdadeiro com pilares moles, o Cb errado com a carga para cima, a contínua sobre viga que cede e uma reprovação falsa no grau de interação.
Corrigidos.

**Pendências:** entra na pilha, depois do #2705. Fila: barras sobre os apoios na prancha, a inércia da laje no pórtico e a seção com a armadura (L.2.4 e L.2.5) nos perfis de mesa larga.
