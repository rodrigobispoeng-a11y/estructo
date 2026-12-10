## 10/12/2026 — OBRA-3 R02: vigas da Cobertura (folhas 024 a 026)

- V315 (10/75): no Estructo a viga tem um apoio só (P908, no fim); as faces do P907 no desenho do TQS (x = ±2,5) casavam
  com as do P908 com os mesmos 2 votos, o x = 0 do TQS ia para o fim da viga e as barras saíam depois do concreto (o
  detalhe ficava com 83 cm de largura e não cabia na folha 025). `armadura_vigas._origem_pelas_faces`: no empate de
  votos, fica o deslocamento com mais linhas verticais do TQS dentro da viga, e então o menor. Teste
  `test_origem_pelas_faces_com_um_apoio_so_no_fim`.
- Com isso a 025 recebe V313 a V317 e a 026 V318 a V324 (a entrega tem 4 folhas: V301–V309, V310–V315, V316–V323, V324).
- Lado a lado em privado/OBRA3-EMISSAO/r02/024..026-vigas-cob-lado-a-lado.png. Pendente: P907 não é apoio da V315 no
  modelo (falta o nome dele na elevação).
