## 27/12/2026 — AS.9i9: a barra metálica solta na flecha e na fissuração da viga de concreto

**O que mudou:** a barra metálica solta, ou a carga num nó de aço, apoiada numa viga de concreto entra na grelha do pavimento, de onde saem a flecha e a fissuração. Antes só entrava no
dimensionamento, contra a segurança. A força vem do pórtico, como a do pilar que nasce na viga. No processamento global, a planta com barra apoiada espera o pórtico.

**Medida:** viga de 20 × 50 com 6 m, biarticulada, com barra de 4 m no meio do vão (20 kN/m permanente e 10 variável): momento frequente de 11,2 para 84,4 kN·m, flecha de 0,15 para 1,05 cm e abertura de
fissuras de zero para 0,21 mm. O momento de cálculo é o mesmo, 143,4 kN·m.

**Oráculos:** reação e momento da barra biarticulada, à mão; a mesma viga com a reação lançada como carga pontual (flecha e fissuras iguais); braço engastado (força e momento no nó).

**Dúvidas:** D-4360. **Testes:** `tests/test_barra_na_grelha_as9i9.py`. Sem mudança de tela nem de prancha.
