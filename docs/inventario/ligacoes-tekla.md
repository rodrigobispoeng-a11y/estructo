# Ligações do Tekla Structures e as do Estructo

Levantamento de 25/12/2026 (pedido do Eng. Rodrigo: «Traga todos os tipos de ligação do tekla»), pela lista pública de componentes de aço do Tekla Structures 2025, em
<https://support.tekla.com/doc/tekla-structures/2025/com_steel_end_plates> e páginas irmãs. São 207 componentes de ligação e detalhe em 24 categorias. Muitos são variantes do mesmo arranjo, com outra
norma ou outro padrão de furos; por isso cada bloco abaixo entra como um ou dois modelos com opções, e não como uma tela por componente.

- A repartição foi feita pelo nome e pela categoria do componente. Quem abrir um bloco confere a página de cada um antes de começar.
- O Tekla modela a ligação, não a dimensiona: aqui cada tipo entra com cálculo por elementos finitos (NBR 8800:2024), medidas sugeridas, detalhe em DXF e conferência à mão. A calibração segue o CYPE Connect.
- Fora desta lista: escadas, guarda-corpos, furação e chapa de caldeiraria, geração de treliças, terças e torres, que são ferramentas de modelagem e não ligações.
- «Já calculadas» quer dizer que o arranjo existe na calculadora, não que todas as opções do componente do Tekla existem.

| Bloco | Componentes | O que é |
|---|---|---|
| Já calculadas | 30 | Chapa de topo, chapa simples, cantoneiras, viga soldada, emendas de viga, placa de base, chapa de nó com cantoneira ou U, enrijecedores e recorte |
| MET.14g Vigas dos dois lados do apoio | 10 | Pilar ou viga de apoio com uma viga de cada lado, na mesma conta |
| MET.14h Mísula, joelho e cumeeira | 5 | Pórtico de galpão |
| MET.14i Ligação rígida com chapas de mesa | 5 | Chapas nas mesas soldadas ou parafusadas, tampa do pilar, reforço da alma do pilar |
| MET.14i2 Chapa de topo com chapas de mesa | 4 | Chapa de topo com chapas que compensam a mesa cortada, em viga com viga ou no pilar |
| MET.14j Contraventamentos | 14 | Chapa no canto entre viga e pilar ou base, cruzamento do X, barra redonda com esticador |
| MET.14k Apoio por assento | 21 | Viga sobre o pilar, cantoneira de assento, console |
| MET.14l Emendas de pilar, cantoneira e viga caixão | 15 | Contínuas ou de topo |
| MET.14m Variantes da chapa simples | 26 | Altura total, soldada na mesa, com enrijecedor, perfil T |
| MET.14n Bases reforçadas | 8 | Com nervuras, de barra de seção variável, de apoio |
| MET.14o Tubos | 22 | Pilar, diagonal, emenda e base de tubo redondo, quadrado e retangular |
| MET.14p Terças e perfil formado a frio | 8 | Transpasse, luva, suporte e travamento |
| MET.14q Seção variável e torres | 12 | Vigas e pilares de altura variável, diagonais no montante de cantoneira |
| MET.14r Chapa dobrada, joist, offshore e chapa embutida no concreto | 19 | Pouco usadas no escritório |
| Fora do cálculo | 8 | Peças de montagem, madeira ou ferramentas de corte: não transmitem esforço de barra a barra |

## Já calculadas

Chapa de topo: End plate (29), Simple end plate (32), End plate (101), End plate (144) · Chapa simples: Shear plate (34), Shear plate simple (35), Shear plate (103), Shear plate simple (146) · Cantoneiras: Angle cleat (3), Simple clip angle 2 (82), Clip angle (116), Clip angle (141) · Emendas: Joining plates (14), Splice connection (77), Beam to beam stub connection (135) · Placa de base: Simple base plate (55), Base plate (1004), Simple base plate 2 (1031), Base plate (1042) · Soldadas: Fitting (13), Welded column (31), Welded column with stiffeners (128) · Enrijecedores: Stiffeners (1003), Horizontal stiffener (1017), Column stiffeners (1030), Stiffeners (1041), Multiple stiffeners (1064) · Contraventamento: Bolted gusset (11), Bolted gusset (196) · Recorte: New notch (49).

## MET.14g Vigas dos dois lados do apoio (feito em 25/12/2026)

Chapa de topo: Column - 2 beams (14), Two-sided end plate (24), Two side end plate (34), Two sided end plate (115), Two sided end plate (142) · Chapa simples: Two sided shear plate (118) · Cantoneiras: Two sided angle cleat (25), Two sided clip angle (117), Two sided clip angle (143) · Soldadas: Welded beam to beam (123).

## MET.14h Mísula, joelho e cumeeira (feito em 25/12/2026)

Mísula: Haunch (40), Cranked beam (41), Eaves haunch (102), Apex haunch (106) · Perfil soldado: PEB Knee joint (S93), com perfis de altura constante; a seção variável fica no MET.14q.

O enrijecedor Morris do Haunch (40) e do Eaves haunch (102) entra pelos enrijecedores livres (MET.13d). O Fit haunch (51) passou para o MET.14i: pela página do Tekla, é uma chapa parafusada sobre a mesa da viga e o topo do pilar.

## MET.14i Ligação rígida com chapas de mesa (feito em 26/12/2026)

Momento: Moment connection (130), Bolted moment connection (134), Moment connection (181) · Soldadas: Doubler plate (1022) · Chapa sobre a mesa: Fit haunch (51).

O calço do 134 e a ligação na alma do pilar ficam de fora.

## MET.14i2 Chapa de topo com chapas de mesa (feito em 27/12/2026)

Chapa de topo: Double plate (50), Partial stiff end plate (65), End plate with compensating flange plates (111), Two-sided end plate with compensating flange plates (112).

Três arranjos: chapas de compensação dos dois lados da alma recortada (111, 112), chapa frontal com nervura por fora das mesas da viga de apoio (65) e duas vigas com chapas de topo parafusadas uma na outra em cima do pilar (50). Ficam de fora os enrijecedores deitados, calços, a chapa de baixo e a nervura parcial do 65; as chapas com orelhas e a folga entre elas do 50; o chanfro de fora das chapas do 111.

## MET.14j Contraventamentos (feito em 26/12/2026)

Emendas: Turnbuckle connection (126) · Contraventamento: Simple bolt connection (5), Bracing cross (19), Traction bar (52), Gusseted cross (62), Std bracing connection (67), Portal bracing (105), Central gusset (169), Windbracing (1), Windbracing 2 (16), Windbrace connection (110) · Contraventamento de canto: Corner bolted gusset (57), Wraparound gusset (58), Heavy brace (165).

Três arranjos: chapa de nó soldada no canto, com cantoneira, U ou barra redonda; cruzamento do X com chapa no meio ou com um parafuso; barra redonda com chapa de ponta e esticador. A chapa que contorna o pilar (58) e os dois lados do pilar e da base vieram na MET.14j2. Ficam de fora as nervuras na chapa (165) e a cantoneira entre a chapa e o pilar (opção do 57).

## MET.14k Apoio por assento (feito em 26/12/2026)

Chapa de topo: Seating cap plate (2), Bolted cap plate (27), Stiffened end plate (27), Stub connection (119), HQ End plate (97) · Assento: Bearing plate (7), Stiffener seating (12), Stub (28), Seating (30), Seating with nail (36), Seating cap (37), Seating (39), U.S. Seat connection (72), U.S. Seat connection 2 (73), U.S. Seat connection 3 (74), U.S. Seat connection 4 (75), Angle profile box (170), Stub plate (1013), Angle profile box (1040), U.S. Seat detail (1048), U.S. Seat detail 2 (1049).

Quatro arranjos: cantoneira de assento, console de chapas (com nervuras ou em I), chapa grossa soldada e viga por cima do pilar ou de outra viga, com calço. O MET.14k2 fez as duas vigas na mesma tampa (39) e a viga
inclinada (37). O assento em T (1049) é o console de uma nervura com a ponta da altura dela. Ficam para o MET.14k4: a cantoneira dobrada no ângulo e o furo oblongo (74, 75), grampos (36), o perfil HQ do 97 e dois perfis lado a lado (28). O Stub connection (119) é a emenda com chapa de topo, já calculada.

## MET.14l Emendas de pilar, cantoneira e viga caixão (feito em 26/12/2026, menos o que ficou para o MET.14l2)

Chapa de topo: Spacer plate (48), End plate detail (1002), Connection plate (1026) · Emendas: Column splice (42), Box girder splice (45), Diagonal splice (53), Moose splice (125), Column splice (132), Stub (133), Column site weld splice (137), 2L Splice (152), L splice (175), Parallel L profiles (176) · Perfil soldado: Batten plates (S85), Twin profile connection plate (1046).

Pilar: talas nas mesas (por fora, por dentro ou dos dois lados) e na alma, com calços quando os perfis têm alturas diferentes (42, 125 e 132), ou uma chapa de topo em cada pilar (133, 1002, 1026).
Cantoneira: cobrejunta de cantoneira por fora ou por dentro, chapas nas duas abas, ou traspasse (53, 175, 176). O Spacer plate (48) é calço de montagem e não tem conta própria.
Viga caixão e tubo retangular (MET.14l2a, só o cálculo): chapas nas quatro faces, soldadas embaixo e parafusadas em cima (45), e solda de topo na obra com orelhas de montagem (137). Os diafragmas internos ficam de fora.
Com chapa no meio (MET.14l2b, só o cálculo): chapa divisória entre os dois pilares, com cantoneiras nas almas (132), e duas cantoneiras com chapa entre as abas e, se preciso, outra nas abas livres (152).
Travessas (MET.14l2c, só o cálculo): chapas soldadas ou parafusadas nas mesas de dois perfis afastados (S85) e a chapa entre dois perfis encostados, em cantoneiras ou U (1046).

## MET.14m Variantes da chapa simples

Chapa simples: Stiffened shear plate (17), Welded tee (32), Shear plate welded top (36), Fitted shear plate (38), Shear plate to top special (38), Shear plate full depth special (39), Welded shear plate (43), Hql connection (46), H&V Shear plate (64), Shear tab plate connection (80), Full depth shear plate (81), Beam with stiffener (129), Column with shear plate (131), Welded to top flange (147), Welded to top flange S (149), Column with stiffeners W (182), Full depth (184), Full depth S (185), JP Full depth special (185), Column with stiffeners (186), Column with stiffeners S (187), Column with stiffeners (188) · Enrijecedores: Gusset stiffeners (171), Standard gusset (1065) · Recorte: Notch (76), Stiffened notch (1006).

## MET.14n Bases reforçadas

Chapa de topo: LProf base detail (1020) · Placa de base: U.S. Base plate connection (71), Stiffened base plate (1014), Web stiffened base plate (1016), U.S. Bearing plate (1044), U.S. Base plate (1047), Base plate (1053), Tapered column base plate (1068).

## MET.14o Tubos

Chapa simples: Shear plate to tube column (47), Shear plate tube column (189) · Emendas: Tube splice (6), Muffe (26), Tab plate (33), Round joining plates (124) · Placa de base: Circular base plates (1052), Box column base plate (1066) · Assento: Column tube seating (100), Tube seat (104) · Soldadas: Round tube (23) · Tubos: Squeezed tube bolted (102), Squeezed tube (103) · Contraventamento: Welded gusset (10), Tube gusset (20), Tube crossing (22), Wrapped cross (61) · Contraventamento de canto: Corner tube gusset (56), Hollow brace wraparound gusset (59), Wraparound gusset cross (60), Corner wrapped gusset (63) · Perfil soldado: Pipe column and beam panel zone (21).

## MET.14p Terças e perfil formado a frio

Formado a frio: Cold rolled overlap (1), Cold rolled sleeved (2), Bridging (80) · Terças: Wooden purlin shoe (15), Purlin 1 (61), Rail connection (70), Purlin connections (93), Tube rail (113).

## MET.14q Seção variável e torres

Torre: Bolted gusset brace (167), Bolted bridge brace (169), Bolted brace (181), Bolted plate brace (182), Tower 1 diagonal (87), Tower 2 diagonal (89), Leg - 2 & 3 diagonals (177), Leg - 1 diagonal (178) · Perfil soldado: Tapered column (136), Tapered beam to tapered column (197), Tapered column to tapered beam (199), Tapered beam to beam (200).

## MET.14r Chapa dobrada, joist, offshore e chapa embutida no concreto

Chapa dobrada: Bent plate (151), Bent plate (190) · Soldadas: Cross (4), Weld preparation (44), Beam prep (183) · Contraventamento: Bent gusset (140) · Treliça leve (joist): Joist to beam, type 1 (160), Joist to column, type 1 (161), 2-Sided joist to column (162), Joist to column, type 2 (163), Joist to beam and column (164), Joist bearing plate (1067) · Offshore: Offshore (9), Offshore Z (192), Offshore U (193), Offshore (194), Offshore 4 (195) · Outras: Wind column (5), Cast-in plate (1069).

## Fora do cálculo

Terças: Generation of purlins (50) · Outras: Plate with nail (47), Panel stabilizer (114), Shear stud (1010), Stub (1011), Wood girder bearing (1015), Lifting alignment pieces (1031), Angle cut (1057).
