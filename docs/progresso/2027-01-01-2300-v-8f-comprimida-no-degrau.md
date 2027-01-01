## 01/01/2027 — V.8f: armadura comprimida do apoio com degrau no fundo da viga

- Erro corrigido, contra a segurança: no apoio com armadura dupla em que a altura da viga muda, o detalhe saía com a As′ embaixo abaixo da
  pedida (7,71 contra 8,53 cm², por exemplo). A barra da viga mais alta para no apoio e a da mais rasa era curta. Agora a mais rasa é esticada
  até a soma ancorada chegar à As′ nas duas faces (D-4554).
- No balanço e no vão sem positivo, quando os ø12,5 da As′ não cabem na largura, entra a bitola seguinte; antes ficavam 2 ø10 (1,57 contra 13,38 cm²).
- Entre duas armações da mesma viga, a que cobre a As′ vence a mais leve.
- No apoio largo (40 a 60 cm) a ponta da barra mais rasa ficava dentro dele e a falta continuava (5,53 contra 7,25 cm²); achado na revisão e corrigido.
- Saiu o aviso «a barra comprimida pede … além da face e o degrau só deixa …»: aparecia também onde a soma das barras bastava. Fica o aviso da
  conferência do apoio inteiro, com a área que há e a pedida, medido agora com as barras já nas pontas finais.

Medida, as mesmas 202 vigas sorteadas (sementes 1 e 2), antes e depois: 6 com falta contra nenhuma; aço de 26 497,8 para 26 499,3 kg; avisos de 84 para 63.
As 12 vigas com falta de outras sementes também saem certas.

Pendências (V.8g): negativo escalonado que deixa uma face de apoio sem a As mínima de cima (1,74 contra 1,80 cm²; 3,14 contra 4,59 no P2 da capa de
`test_capa_vaos_curtos_pre11f.py`): impedir a troca contraria o detalhe da D-3708, que o teste fixa; decidir antes. Seção «Vão» com o pico sobre o eixo do apoio (1,33 contra 1,35 cm²): a barra da viga mais alta termina ali com gancho, que a conferência
não conta; falta decidir se conta. Apoio extremo com armadura dupla sem trecho reto que baste: só o aviso, como antes (D-2621).

Furo perto do apoio não limita a barra esticada (não testado). O sorteio só confere as vigas que têm pedido calculado.

Detalhe de viga já gravado só muda ao ser refeito. Teste: `tests/test_comprimida_no_degrau_v8f.py`. Captura: `docs/capturas/V.8f-antes-depois.png`.
