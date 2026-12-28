## 28/12/2026 — Pilha do steel deck (AS.9i a AS.9l5) na main

- O ramo da AS.9l5 recebeu o #2632 (calha entre águas), a main até o #2885 e o #2775 (vãos), que contém o #2745 (telha e parafusos).
- Carga concentrada do piso: nas etapas de montagem entra na fração das variáveis; a torção da barra inteira e os nós (chapas, ligações do projeto, soldas e alma do pilar) levam as posições de todas as peças;
  nos tubulões, blocos e sapatas da interação, afrouxam os mesmos tirantes da combinação sem ela (D-4123).
- Carga concentrada com vãos na laje: o vão não conta como balanço da travessa, e o barrote do requadro também a recebe. O reforço de barras em volta do vão não a conta, e a prancha avisa.
- As barras ao longo das vigas mistas acabam antes dos vãos da laje (D-4229), e as de reforço dos vãos seguem a numeração delas.
- A vibração do piso com vão médio ou grande sai com o aviso de que a conta é a do piso inteiro (D-3906).
- Testes: `tests/test_carga_concentrada_na_etapa_as9.py` e os últimos de `test_carga_concentrada_radier_as9i5.py` e `test_barras_viga_mista_as9l5.py`.

Pendências: carga concentrada na armadura em volta dos vãos (D-3908); vibração com vãos (D-3906).
- Junção com o #2783 (macros espelhadas, D-4241 a D-4244): o vão da cobertura e o do piso ficam no lugar depois de espelhar, girar ou copiar a planta, com as cargas postas à mão. O vão repetido não é mais recusado quando há uma cópia do galpão na mesma linha. Testes em `tests/test_vaos_depois_do_espelho.py`.
- Pendências vistas na revisão, que já existiam: com o vão num painel contraventado, a terça que servia de escora é cortada sem aviso, e a escora refeita passa pelo vão; quando o pórtico muda de altura, as peças em volta do vão nascem de novo e perdem a carga posta à mão.
- Junção com o #2836 (parede e alma do pilar na solda da viga): as vigas do nó e o pilar se leem com a carga concentrada nas mesmas posições (D-4123), e a escolha da cantoneira nas almas segue valendo com o filtro novo do pilar. Testes em `tests/test_alma_do_pilar_carga_concentrada.py`.
