# Integração Gemini 1.5 Pro com CrewAI - Explicação Técnica

## Visão Geral

Este documento explica como o **Google Gemini 1.5 Pro** integra-se com o framework **CrewAI** para criar um sistema multi-agente de pesquisa para o setor de Oil & Gas.

---

## 1. Configuração do LLM

### Instanciação do Modelo

```python
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai import HarmBlockThreshold, HarmCategory

llm = ChatGoogleGenerativeAI(
    model="gemini-1.5-pro",
    temperature=0.2,
    google_api_key=os.getenv("GOOGLE_API_KEY"),
    safety_settings={...},
    convert_system_message_to_human=True,
)
```

### Parâmetros Importantes

| Parâmetro | Valor | Descrição |
|-----------|-------|-----------|
| `model` | `gemini-1.5-pro` | Modelo com 2M tokens de context window |
| `temperature` | `0.2` | Baixa temperatura para respostas mais determinísticas |
| `convert_system_message_to_human` | `True` | Converte mensagem de sistema para formato Gemini |

---

## 2. Configurações de Segurança (Setor de Energia)

O setor de Oil & Gas frequentemente discute tópicos que podem ser bloqueados por default em LLMs. As configurações de segurança foram ajustadas:

```python
safety_settings={
    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_ONLY_HIGH,
}
```

**Por que BLOCK_NONE para alguns?**
- **Termos técnicos**: "explosão controlada", "pressão do poço", "GOR" (Gas-Oil Ratio)
- Esses termos são essenciais para discussões técnicas mas podem acionar filtros

---

## 3. Saída Estruturada (JSON) via CrewAI

### O Desafio

O Gemini 1.5 Pro é um modelo de linguagem generalista e não tem nativa suporte a `with_structured_output()` como o OpenAI. No entanto, o CrewAI lida com isso através de:

### Solução Implementada

1. **Agent Backstory**: Define o formato de saída desejado no `backstory` do agente

2. **Task Expected Output**: Especifica o formato esperado

3. **Prompt Engineering**: O CrewAI usa prompts estruturados para guiar o modelo

```python
task = Task(
    description="...",
    expected_output="Resposta em formato JSON com campos: {field1, field2}",
    agent=agent,
)
```

### Exemplo de Saída Estruturada

O CrewAI pode ser configurado para outputting JSON usando:

```python
# No agente, no backstory:
"""
Quando responder, use o seguinte formato JSON:
{
    "resposta": "sua resposta aqui",
    "metricas": {...},
    "fontes": [...]
}
"""
```

### Alternative: Usando o Parser JSON do LangChain

```python
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.pydantic_v1 import BaseModel

class OilGasAnalysis(BaseModel):
    production: float
    reserves: float
    payout_years: float

parser = JsonOutputParser(pydantic_object=OilGasAnalysis)

# Chain: Prompt -> Gemini -> Parser
chain = prompt | llm | parser
```

---

## 4. Context Window de 2M Tokens

Com o Gemini 1.5 Pro, temos **2 milhões de tokens** de context window. Isso permite:

### Vantagens para Oil & Gas

1. **Relatórios Geofísicos Longos**: Relatórios de 100+ páginas podem ser processados integralmente
2. **Menor Fragmentação**:Chunks maiores (8K-16K) em vez de 1K-2K
3. **Histórico de Chat**: Pode incluir mais mensagens no contexto

### Recomendação de Chunking

```python
# Otimizado para Gemini
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=16000,  # Maior que o padrão
    chunk_overlap=1000,
    length_function=len,
)
```

---

## 5. Terminologia de Domínio Preservada

Termos que NÃO devem ser traduzidos ou alterados:

| Termo | Significado |
|-------|-------------|
| Upstream | Exploração e produção |
| Downstream | Refino e distribuição |
| FPSO | Unidade flutuante de produção |
| Payout | Retorno do investimento |
| Brent/WTI |Referências de preço |
| Lâmina d'água | Profundidade do mar |
| GOR | Razão gás-óleo |
| ANP | Agência reguladora brasileira |
| BOPD | Barris de óleo por dia |

---

## 6. Arquitetura de Agentes

### Agente 1: Pesquisador Técnico
- **Role**: Especialista em engenharia de petróleo
- **Tools**: SQL queries, RAG, web search
- **Output**: Dados técnicos, normas ANP

### Agente 2: Analista Estratégico  
- **Role**: Consultor de estratégia de energia
- **Input**: Output do pesquisador técnico
- **Output**: Insights de negócio, viabilidade econômica

### Fluxo
```
User Query 
    -> Technical Researcher (pesquisa dados)
    -> Strategic Analyst (análise de negócio)
    -> Final Result
```

---

## 7. Próximos Passos

1. **Instalar dependências**: `pip install -r requirements.txt`
2. **Configurar API Key**: Adicionar `GOOGLE_API_KEY` no `.env`
3. **Executar teste**: `python -m crew.main`

---

## Referências

- [Google Gemini API](https://ai.google.dev/docs)
- [CrewAI Documentation](https://docs.crewai.com)
- [LangChain Google GenAI](https://python.langchain.com/docs/integrations/chat/google_generative_ai)
