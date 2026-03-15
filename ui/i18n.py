"""
Multi-language support for OG Research Agent
"""

# Translation dictionaries
TRANSLATIONS = {
    "pt": {
        # Main UI
        "page_title": "Agente de Pesquisa OG",
        "page_subtitle": "Pesquisa de petróleo e gás com IA com dados de produção e documentos técnicos",

        # Sidebar
        "sidebar_title": "Configurações",
        "language": "Idioma",
        "filters": "Filtros",
        "field_name": "Nome do Campo",
        "doc_type": "Tipo de Documento",
        "year_min": "Ano Mínimo",

        # Chat
        "chat_title": "Chat",
        "chat_placeholder": "Pergunte sobre produção de petróleo e gás, documentos técnicos ou dados de mercado...",
        "chat_ask": "Faça sua pergunta",

        # Tabs
        "tab_sources": "Fontes",
        "tab_chart": "Gráfico",
        "tab_data": "Dados Brutos",
        "tab_sql": "SQL",

        # Labels
        "no_data": "Nenhum dado disponível",
        "no_sql": "Nenhuma consulta SQL executada",

        # Errors
        "error_processing": "Erro ao processar consulta",
        "error_occurred": "Ocorreu um erro ao processar sua solicitação",

        # Trace
        "trace_title": "Rastreamento de Execução",

        # Filter options
        "all_fields": "Todos os Campos",
        "all_doc_types": "Todos os Tipos",
    },
    "en": {
        # Main UI
        "page_title": "OG Research Agent",
        "page_subtitle": "AI-powered oil & gas research with production data and technical documents",

        # Sidebar
        "sidebar_title": "Settings",
        "language": "Language",
        "filters": "Filters",
        "field_name": "Field Name",
        "doc_type": "Document Type",
        "year_min": "Minimum Year",

        # Chat
        "chat_title": "Chat",
        "chat_placeholder": "Ask about oil & gas production, technical docs, or market data...",
        "chat_ask": "Ask your question",

        # Tabs
        "tab_sources": "Sources",
        "tab_chart": "Chart",
        "tab_data": "Raw Data",
        "tab_sql": "SQL",

        # Labels
        "no_data": "No data available",
        "no_sql": "No SQL query executed",

        # Errors
        "error_processing": "Error processing query",
        "error_occurred": "I encountered an error while processing your request",

        # Trace
        "trace_title": "Execution Trace",

        # Filter options
        "all_fields": "All Fields",
        "all_doc_types": "All Types",
    },
    "es": {
        # Main UI
        "page_title": "Agente de Investigación OG",
        "page_subtitle": "Investigación de petróleo y gas con IA con datos de producción y documentos técnicos",

        # Sidebar
        "sidebar_title": "Configuración",
        "language": "Idioma",
        "filters": "Filtros",
        "field_name": "Nombre del Campo",
        "doc_type": "Tipo de Documento",
        "year_min": "Año Mínimo",

        # Chat
        "chat_title": "Chat",
        "chat_placeholder": "Pregunte sobre producción de petróleo y gas, documentos técnicos o datos de mercado...",
        "chat_ask": "Haga su pregunta",

        # Tabs
        "tab_sources": "Fuentes",
        "tab_chart": "Gráfico",
        "tab_data": "Datos Crudos",
        "tab_sql": "SQL",

        # Labels
        "no_data": "No hay datos disponibles",
        "no_sql": "No se ejecutó ninguna consulta SQL",

        # Errors
        "error_processing": "Error al procesar la consulta",
        "error_occurred": "Encontré un error al procesar su solicitud",

        # Trace
        "trace_title": "Rastreo de Ejecución",

        # Filter options
        "all_fields": "Todos los Campos",
        "all_doc_types": "Todos los Tipos",
    }
}


def get_text(key: str, lang: str = "pt") -> str:
    """
    Get translated text for a given key.

    Args:
        key: Translation key
        lang: Language code (pt, en, es)

    Returns:
        Translated text
    """
    if lang not in TRANSLATIONS:
        lang = "pt"  # Default to Portuguese

    return TRANSLATIONS[lang].get(key, key)
