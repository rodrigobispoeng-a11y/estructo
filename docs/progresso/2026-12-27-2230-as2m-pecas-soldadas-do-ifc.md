## 27/12/2026 — AS.2m: peças de vários perfis soldados do IFC

- A escada e a treliça que vêm do IFC como uma peça só passam a ser barras do modelo, uma por perfil, ligadas aos pilares e às vigas. Antes ficavam no 3D, fora da análise.
- A longarina com o topo em nível segue inteira pelo canto. O pé sem apoio no arquivo e o peso dos degraus, que não entra como carga, saem em avisos.
- Na revisão do arquivo, cada barra da peça guarda o que foi lançado nela, também quando outra sai, quando o perfil muda ou quando o vão cresce.
- No 3D, clicar num perfil da peça escolhe a barra dele.
- Conferido com oito escadas de um IFC de obra (32 barras, pórtico resolvido) e com dois outros IFC, em que nada mudou.
- Testes: nós, pesos e reações à mão; a peça soldada contra os mesmos perfis soltos, com carga, na treliça em W e no quadro entre pilares.
- Fila: a peça com mais de seis perfis ainda é chamada de escada na lista, mesmo quando é treliça.
