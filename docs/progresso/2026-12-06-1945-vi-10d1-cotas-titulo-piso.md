## 06/12/2026 — VI.10d1: cotas dos pisos com título que tem espaço e número

Primeira leitura da OBRA-4 (obra alta, lajes protendidas PavPlus, VI.10d): as plantas «TIPO_01», «TIPO_02»… entravam
com cotas 1, 2, 3 e 4 m e pés-direitos absurdos. Na tabela «Definição de Pisos» do `<planta>.LST` o título do piso é
«TIPO 1», «TIPO 10»; a regex aceitava a coluna Seção com `\d+\b`, que casa com o «3» de «3.42», e o título ficava só
«TIPO», com o «1» virando a cota.

- `estructo/tqs/edificio_pasta.py`: Seção = inteiro isolado (`\d+(?=\s|$)`).
- Teste novo `test_listagem_titulo_do_piso_com_espaco_e_numero` (oráculo: a própria tabela, linha a linha); os testes
  das listagens e da importação do TQS passam.
- Pendente da OBRA-4: pórtico recusa (K6-BARRA-CURTA, offsets cruzados) e a comparação das lajes protendidas.
