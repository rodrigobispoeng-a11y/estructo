Este capítulo é sobre trocar o modelo com as outras pessoas do projeto: mandar a estrutura, receber a hidráulica e descobrir onde um tubo atravessa uma viga antes que a obra descubra.

## Mandar a estrutura

| Quem recebe | Mande | Comando |
|---|---|---|
| Arquitetura e instalações, em programa BIM | IFC | {cmd:bim.exportar_ifc} |
| Quem só tem CAD | DXF 3D, em metros, uma camada por tipo de peça | {cmd:bim.exportar_dxf_3d} |
| Cliente e obra, sem programa nenhum | Viewer | {cmd:documentacao.gerar_viewer} |

Ao exportar o IFC, escolha o edifício inteiro, a planta atual ou só o que está selecionado. Depois o programa pergunta se leva as armaduras. Para compatibilizar, responda **Não**. As barras deixam o arquivo muito maior e não ajudam a achar interferência.

> Exemplo: o IFC do sobrado tem 18 trechos de pilar (6 pilares × 3 lances), 21 trechos de viga (7 vãos × 3 pavimentos), 4 lajes e 6 sapatas: **49 peças**. Conte no programa de quem recebeu. Se o número não bater, falta alguma coisa.

O IFC usa a origem compartilhada do projeto. Combine-a com a arquitetura antes do primeiro envio, no {cap:projeto}.

## O viewer

É um arquivo só, que abre no navegador do computador ou do celular, mesmo sem internet. Ele leva o 3D e os PDFs de folhas que estiverem na mesma pasta. Por isso, emita as folhas antes e grave o viewer junto delas.

![Opções do viewer](bim_viewer.png){w=60}

Os relatórios só ficam disponíveis depois do Processar. Os modelos das outras disciplinas que você importou podem ir junto.

> Nota: se o seu escritório publica no site, a opção da senha deixa as pranchas lá, e não dentro do arquivo. Mande o link e a senha.

## Receber o modelo de outra disciplina

1. {onde:bim.importar_ifc}.
2. Escolha o arquivo e a disciplina. O programa sugere pelo nome do arquivo: «HID» vira hidráulica.
3. O modelo aparece no 3D, junto com a estrutura.

![A estrutura e dois tubos da hidráulica](bim_3d.png)

O olho ao lado de cada modelo, no painel **Modelos**, mostra e esconde. Para enxergar os tubos dentro do concreto, deixe a estrutura transparente.

Quando chegar uma versão nova do arquivo, grave-a por cima da antiga, com o mesmo nome.

## Achar as interferências

{onde:bim.interferencias}. O programa compara cada peça da estrutura com cada peça dos modelos importados. O que se cruza vira um item da compatibilização, com o ponto marcado no 3D. Rode de novo quando quiser: os itens que já existem não se repetem.

![Interferências da hidráulica](bim_itens.png)

> Exemplo: a hidráulica do sobrado tem um ramal horizontal de 100 mm, a 2,75 m do Térreo, e uma prumada de 100 mm. O resultado são **três** itens: o ramal com a V4 do Superior e a prumada com a L1 do Superior e a L1 da Cobertura.

### Tubo que atravessa viga

Quando o tubo é horizontal, o programa oferece criar o furo. O diâmetro é o do tubo mais 5 cm, para a bainha e a montagem. Essa folga é um critério: {cmd:projeto.criterios}, «Vigas: folga do furo de passagem sobre o diâmetro do tubo».

Criar o furo não quer dizer que a viga aguenta. Processe de novo e veja o relatório.

> Exemplo: o furo da V4 sai com 10 + 5 = **15 cm**, e o centro fica 5 cm abaixo do meio da viga. Sobram embaixo 40 / 2 − 5 − 15 / 2 = **7,5 cm** de concreto, onde não cabem as barras. A V4 passa a não atender, e o detalhe dela sai com a tarja «Impossível dimensionar».
>
> Na planta do Superior, clique no furo F1. No painel Propriedades, mude **Largura (ou diâmetro)** para **12,5 cm**, clique em **Aplicar** e processe de novo. O furo agora cabe no que o programa dispensa de verificação (até 12,5 cm e até um terço da altura, 40 / 3 = 13,3 cm), e o aviso some. Sobram 1,25 cm em volta do tubo: combine com quem vai instalar.

Tubo na vertical não vira furo de viga. Se ele só atravessa a laje, lance uma abertura ({cap:lajes}). Se ele bate numa viga, peça para desviar.

## Cobrar e responder

Cada item tem status: «Pendente», «Em análise», «Resolvida» ou «Cancelada». {cmd:bim.compatibilizacao} abre a lista. {cmd:bim.relatorio_compatibilizacao} mostra um cartão por disciplina, com a contagem, e gera o PDF da reunião.

Se a outra equipe usa programa BIM, troque os itens por {cmd:bim.bcf}. O BCF leva o título, os comentários e o ponto de vista. Quando ele volta, os itens que você já tinha ganham as respostas e o status novo, sem repetir.

## Montar um edifício a partir de um IFC

Recebeu a estrutura de outro programa? {onde:bim.edificio_do_ifc} cria um edifício com pilares, vigas, lajes, escadas e fundações de verdade, para calcular aqui. Serve para concreto moldado no local, pré-moldado e aço.

![O que será criado](bim_montar.png){w=85}

A janela mostra a contagem antes de criar. Compare com o que você espera e leia **O que conferir depois de criar**.

> Exemplo: exporte o IFC do sobrado e monte de volta. A tabela traz os mesmos 6 pilares, 15 vigas, 4 lajes e 6 sapatas. As cargas não vêm: o IFC leva a geometria. Lance as cargas antes de processar ({cap:cargas}).

## Volumetria

São sólidos sem função estrutural: a base de um equipamento, um guarda-corpo, uma caixa-d'água. Aparecem no 3D e vão no IFC, mas **não entram no cálculo**, nem como peso.

- {cmd:volumetria.caixa}, {cmd:volumetria.cilindro} e {cmd:volumetria.cone}: dois cliques na planta. As medidas se acertam no painel Propriedades.
- {cmd:volumetria.extrusao}, {cmd:volumetria.revolucao} e {cmd:volumetria.varredura}: para formas que seguem um contorno, um perfil ou um caminho.
- {cmd:volumetria.parametrico}: objetos prontos, com medidas que você muda.
- {cmd:volumetria.uniao}, {cmd:volumetria.diferenca} e {cmd:volumetria.intersecao}: combinam os sólidos selecionados. {cmd:volumetria.separar} devolve os originais.

![Base de equipamento na Cobertura](bim_volumetria.png)

> Exemplo: uma base de 2,00 × 1,50 × 0,15 m com um furo de 30 cm no meio. Lance a caixa e mude a altura para 15 cm. Lance o cilindro no centro, com 15 cm de raio. Selecione os dois e use {cmd:volumetria.diferenca}. Na pergunta, escolha a caixa como o sólido que fica. O volume é 2,00 × 1,50 × 0,15 − π × 0,15² × 0,15 = **0,439 m³**, o mesmo do painel.
>
> De concreto, ela pesa 0,439 × 2,55 = 1,12 tf. Como a volumetria não pesa na laje, lance esse peso: 1,12 / (2,00 × 1,50) = **0,37 tf/m²**, com {cmd:cargas.area_regiao}.

### Treliças

{onde:volumetria.trelica}: clique nos dois apoios. A janela abre com o vão pronto, e você escolhe o tipo, as alturas e os montantes.

![Treliça Pratt de 10 m](bim_trelica.png){w=80}

Serve para mostrar a cobertura no 3D e no IFC. Para calcular uma cobertura de aço, use o {cap:metalica}.

## Tekla Structures

Com o Tekla aberto no mesmo computador:

- {cmd:bim.importar_tekla} cria uma obra nova com a estrutura do modelo.
- {cmd:bim.enviar_tekla} leva o edifício para lá, com peças nativas. Enviar outra vez atualiza, sem duplicar.
- {cmd:bim.atualizar_tekla} traz de volta o que mudou lá. Você vê a lista antes de aceitar.

## Outro programa de cálculo

A segunda aba do BIM troca a obra com outro programa de cálculo. Ela faz dois trabalhos, cada um com a sua ordem.

**A obra já foi feita lá:**

1. {cmd:bim.importar_tqs} cria uma obra nova a partir da pasta do edifício.
2. {cmd:bim.conferir_forma_tqs} compara a planta importada com a fôrma original.
3. {cmd:bim.conferir_tqs} compara o aço de cada detalhe.

**A obra está aqui e você quer calcular lá:**

1. {cmd:bim.enviar_tqs} grava uma pasta com o que é preciso para montar o edifício.
2. Processe lá e use {cmd:bim.trazer_tqs}. Ele confere a montagem e abre a comparação dos resultados.
3. Se você mudou algo lá, {cmd:bim.atualizar_original_tqs} traz a mudança para cá.

Nenhum desses comandos muda a obra feita lá.
