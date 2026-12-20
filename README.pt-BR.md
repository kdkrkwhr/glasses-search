# glasses-search

[English](README.md)

Um cliente experimental para encontrar resumos de contexto de IA publicados por sites e apresentá-los em óculos inteligentes. Ele torna o contexto da página acessível de relance, mantendo um caminho para a fonte.

> Status: apenas planejamento. Ainda não há cliente executável, dispositivo compatível nem formato de resumo implementado.

## Como funciona

| 🌐 Site | → | 📄 Resumo de contexto de IA | → | 🕶 Óculos inteligentes |
| --- | --- | --- | --- | --- |
| Publica o contexto da página | | Fatos, fonte e data | | Visão de relance |

Um site participante publica um resumo para uma página. O cliente o descobre e busca, e apresenta uma visão compacta com link para a fonte e data quando disponíveis. Se não houver resumo, deve informar isso em vez de inventar uma resposta.

## Um possível uso

Em uma página de projeto de bairro, um visitante poderia ver de relance o nome do projeto, a etapa atual e o aviso mais recente, e então abrir a fonte original para obter detalhes. Isto é uma ilustração, não um recurso em funcionamento; outros sites poderiam publicar resumos adequados às suas próprias páginas.

## Primeiro marco

| Etapa | Resultado planejado |
| --- | --- |
| Descobrir | Definir um resumo versionado e descobrível e publicar um exemplo em um site. |
| Exibir | Buscar o resumo e mostrar os fatos principais, a fonte e a data em um visualizador mínimo. |
| Testar | Experimentar um dispositivo ou simulador; verificar os limites de entrada, rede e exibição. |

## Limites de projeto

"Resumo de contexto de IA" é um termo de trabalho, não um padrão adotado. Descoberta, esquema, atualização e tratamento de erros ainda precisam ser projetados. Um resumo não deve ser tratado como informação atual verificada quando sua data ou fonte estiver ausente ou desatualizada.

A escolha do dispositivo, o SDK, as permissões, a conectividade e as restrições de entrada e exibição ainda precisam ser avaliados; a compatibilidade não é garantida. Este repositório é um conceito de cliente. Cada site participante publicaria e manteria seu próprio contexto.
