## 24/12/2026 — VI.10e2: rampas da escada ligadas aos patamares e aviso de deslocamento absurdo (D-2910, D-2911)

Na OBRA-7, as lajes L8001 e L8003 do 03-TOPO-FUND2 desciam até 65 mm na grelha e 1,79 m no pórtico só com o peso próprio. São rampas de
escada com os lados livres. A importação as lançava planas no nível da planta, soltas dos patamares L103 e L102, que são níveis
auxiliares com grelha própria: elas pendiam só da quina de dois pilares. O lançamento da obra no TQS está certo.

O que mudou:

- a importação guarda o desnível de cada vértice da rampa e a ponta sobre viga fictícia (`Laje.rampa`, `Laje.rampa_apoiada`);
- o patamar na cota da ponta da rampa, com as vigas e lajes ligadas a ele, entra na grelha da planta; no Modelo VI as barras vão inclinadas,
  com a carga em projeção, como no arquivo do TQS;
- a laje ou viga que desce mais de 5 cm em relação ao próprio apoio, só com o peso próprio, vira aviso na Central (`K3-DESLOCAMENTO` e
  `K2-DESLOCAMENTO`; critério `analise_deslocamento_absurdo`);
- a rampa que não dá para ligar também avisa (`K3-RAMPA-SOLTA`).

OBRA-7 depois da correção, com o peso próprio: 3,9 mm na grelha e 4,2 mm no pórtico inteiro, sem nenhum nó abaixo de 50 mm e sem aviso. O
TQS dá 2,3 mm. A L8003, que não dimensionava, passa a ter positivo de ø10 c/12.

O revisor reprovou duas vezes. Os achados que mudavam resultado foram corrigidos com teste: carga da ponta de escada no patamar, viga da planta sobre a
do patamar, pé da rampa junto de um pilar e rampa que chega na viga da borda do patamar.

Pendências: as obras já importadas precisam ser importadas de novo para ganhar os dados da rampa; a planta e o 3D ainda a mostram plana; a L8001 e a
L102, de contorno recortado, seguem sem armadura automática; a carga do pé não vai ao pavimento de baixo.

Testes: `test_rampa_patamares_d2910.py`, `test_importar_ldf.py` e os vizinhos da grelha, da escada e do Modelo VI.
