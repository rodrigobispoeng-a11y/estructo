## Modelagem

| O que acontece | O que fazer |
|---|---|
| Clico na laje e nada é selecionado | Clique no título dela. O meio da laje não seleciona |
| Clico e nada é selecionado | Veja se há um filtro de seleção ligado na barra de estado ou um comando em andamento. `Esc` encerra o comando |
| A laje não acha o vazio | Uma das vigas do contorno não chega ao apoio. Use {cmd:modelagem.conectividade} |
| O ponto trava no lugar errado | Há capturas demais ligadas. Desligue as que não usa na barra de estado |
| A viga só anda na horizontal e na vertical | O ortogonal está ligado. `F10` desliga |
| Um elemento sumiu da tela | Pode estar oculto ou num layer desligado. Veja {cmd:modelo.layers} e {cmd:modelo.grupos} |
| O pilar não aparece numa planta | Ele nasce acima ou morre abaixo dela. Use {cmd:pilares.nascer_morrer} |
| Um botão não está no ribbon | A frente pode estar desligada no projeto ({cmd:projeto.funcionalidades}), ou o comando pode ser de outro tipo de edifício |

## Processamento

| O que acontece | O que fazer |
|---|---|
| «Processamento bloqueado» | Há erro de consistência. Clique nos números da barra de estado para ver a lista |
| «Não ok» | A verificação foi feita e não passou. O motivo está na mesma linha, com o que aumentar |
| «Sem dimensionamento» | O programa não chegou a uma armadura com aquelas medidas. Leia o motivo: normalmente falta altura ou largura |
| A tensão no solo não é verificada | Falta a tensão admissível nas propriedades da sapata |
| O resultado não mudou depois da alteração | O relatório é do último processamento. Processe de novo (`F5`) |

## Arquivo

| O que acontece | O que fazer |
|---|---|
| Preciso voltar ao projeto de ontem | {cmd:ferramentas.versoes} lista as versões guardadas |
| O arquivo está grande para enviar | {cmd:ferramentas.compactar} grava uma cópia menor; {cmd:ferramentas.restaurar} a abre |
| O programa fechou sozinho | Abra de novo e aceite a cópia de recuperação, se for oferecida |

## Quando pedir ajuda

Anote a versão do programa, que aparece ao lado do nome da obra e em {cmd:programa.sobre}, diga o que você fez antes do problema e mande o arquivo compactado do projeto.
