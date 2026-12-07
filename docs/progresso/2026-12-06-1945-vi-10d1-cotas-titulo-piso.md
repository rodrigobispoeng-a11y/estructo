## 06/12/2026 — VI.10d1: cotas dos pisos com título que tem espaço e número

Primeira leitura da OBRA-4 (obra alta, lajes protendidas PavPlus, VI.10d): as plantas «TIPO_01», «TIPO_02»… entravam
com cotas 1, 2, 3 e 4 m e pés-direitos absurdos. Na tabela «Definição de Pisos» do `<planta>.LST` o título do piso é
«TIPO 1», «TIPO 10»; a regex aceitava a coluna Seção com `\d+\b`, que casa com o «3» de «3.42», e o título ficava só
«TIPO», com o «1» virando a cota.

- `estructo/tqs/edificio_pasta.py`: Seção = inteiro isolado (`\d+(?=\s|$)`).
- Teste novo `test_listagem_titulo_do_piso_com_espaco_e_numero` (oráculo: a própria tabela, linha a linha); os testes
  das listagens e da importação do TQS passam.
- Pendente da OBRA-4: pórtico recusa (K6-BARRA-CURTA, offsets cruzados) e a comparação das lajes protendidas.

### VI.10d1 (b): offset «cruzado» falso no pórtico (D-1260)

Com as cotas certas o pórtico da OBRA-4 parava em K6-BARRA-CURTA na V27 da fundação: o nó do pilar fica 0,70 m ao lado
da ponta da viga e o trecho deformável sai a 90° da reta entre os nós. A checagem (`analitico/checagem.py`) passa a
chamar de cruzado só o trecho que aponta para trás, a mais de 120°. Teste novo
`test_pilar_ao_lado_da_ponta_da_viga_nao_e_offset_cruzado`; o de offsets que se cruzam de fato continua.

### VI.10d1 (c): negativo do apoio sem momento negativo

Com o pórtico resolvido, a armação de uma viga da OBRA-4 quebrava (`armar_viga`, trecho None): o apoio tem seção de
flexão negativa, mas a envoltória não tem M < 0 ali. O negativo passa a ficar centrado no apoio, com aℓ + ℓb de cada
lado (`_trecho_negativo_no_apoio`). Teste `test_vigas_negativo_sem_momento_vi10d.py` (oráculo à mão).
