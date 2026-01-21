"""
Ejemplo simple de uso del servidor MCP de Pokémon.

Este script demuestra cómo:
1. Conectarse al servidor MCP
2. Listar herramientas disponibles
3. Invocar herramientas individuales
4. Procesar resultados
"""

import asyncio
import json
from pathlib import Path
from dotenv import load_dotenv

# Cargar variables de entorno
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

import os
from langchain_mcp_adapters.client import MultiServerMCPClient

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp/")


async def example_1_list_tools():
    """Ejemplo 1: Listar todas las herramientas disponibles."""
    
    print("\n" + "="*70)
    print("EJEMPLO 1: Listar herramientas disponibles")
    print("="*70 + "\n")
    
    client = MultiServerMCPClient({
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        }
    })
    
    try:
        tools = await client.get_tools()
        
        print(f"📦 Total de herramientas: {len(tools)}\n")
        
        for i, tool in enumerate(tools, 1):
            print(f"{i}. {tool.name}")
            print(f"   Descripción: {tool.description}")
            
            # Mostrar parámetros si están disponibles
            if hasattr(tool, 'schema'):
                schema = tool.schema
                if isinstance(schema, dict) and 'properties' in schema:
                    params = schema['properties'].keys()
                    print(f"   Parámetros: {', '.join(params)}")
            print()
    
    finally:
        await client.close()


async def example_2_call_single_tool():
    """Ejemplo 2: Invocar una herramienta individual."""
    
    print("\n" + "="*70)
    print("EJEMPLO 2: Invocar herramienta individual")
    print("="*70 + "\n")
    
    client = MultiServerMCPClient({
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        }
    })
    
    try:
        # Invocar retrieve_pokemon_context
        pokemon_name = "Pikachu"
        print(f"🔍 Obteniendo contexto de: {pokemon_name}\n")
        
        tools = await client.get_tools()
        retrieve_tool = next((t for t in tools if t.name == "retrieve_pokemon_context"), None)
        
        if not retrieve_tool:
            print("❌ Herramienta no encontrada")
            return
        
        # Llamar la herramienta
        result = await retrieve_tool.invoke({"pokemon_name": pokemon_name})
        
        print(f"📄 Resultado (primeros 500 caracteres):")
        print("-" * 70)
        result_text = result if isinstance(result, str) else str(result)
        print(result_text[:500] + ("..." if len(result_text) > 500 else ""))
        print("-" * 70)
        print(f"\n✅ Total de caracteres: {len(result_text)}")
    
    except Exception as e:
        print(f"❌ Error: {e}")
    
    finally:
        await client.close()


async def example_3_chained_tools():
    """Ejemplo 3: Invocar múltiples herramientas en cadena."""
    
    print("\n" + "="*70)
    print("EJEMPLO 3: Cadena de herramientas")
    print("="*70 + "\n")
    
    client = MultiServerMCPClient({
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        }
    })
    
    try:
        pokemon_name = "Charizard"
        tools_dict = {t.name: t for t in await client.get_tools()}
        
        # Paso 1: Recuperar contexto
        print(f"1️⃣  Recuperando contexto de {pokemon_name}...")
        context = await tools_dict["retrieve_pokemon_context"].invoke(
            {"pokemon_name": pokemon_name}
        )
        context_str = context if isinstance(context, str) else str(context)
        print(f"   ✅ Obtenidos {len(context_str)} caracteres\n")
        
        # Paso 2: Procesar y traducir estadísticas
        print("2️⃣  Procesando y traduciendo estadísticas...")
        stats = await tools_dict["process_and_translate_stats"].invoke(
            {"raw_text": context_str}
        )
        stats_str = stats if isinstance(stats, str) else str(stats)
        print(f"   ✅ Procesadas estadísticas\n")
        
        # Paso 3: Extraer resumen breve
        print("3️⃣  Extrayendo resumen breve...")
        brief = await tools_dict["extract_pokemon_brief"].invoke(
            {"raw_context": context_str, "max_lines": 3}
        )
        brief_str = brief if isinstance(brief, str) else str(brief)
        print(f"   ✅ Resumen:\n   {brief_str[:100]}...\n")
        
        # Paso 4: Descargar imagen
        print("4️⃣  Descargando imagen...")
        image_path = await tools_dict["download_pokemon_image"].invoke(
            {"pokemon_name": pokemon_name}
        )
        image_str = image_path if isinstance(image_path, str) else str(image_path)
        print(f"   {'✅' if 'Error' not in image_str else '⚠️'} {image_str}\n")
        
        # Paso 5: Guardar Markdown
        print("5️⃣  Guardando reporte Markdown...")
        report_content = f"""# {pokemon_name}

## Resumen
{brief_str}

## Estadísticas
{stats_str[:300]}...

---
*Generado automáticamente por PokémonMCP*
"""
        
        report_path = await tools_dict["save_pokemon_markdown"].invoke({
            "pokemon_name": pokemon_name,
            "content": report_content
        })
        report_str = report_path if isinstance(report_path, str) else str(report_path)
        print(f"   ✅ {report_str}\n")
        
        print("="*70)
        print("✅ Cadena de herramientas completada exitosamente")
        print("="*70)
    
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await client.close()


async def example_4_error_handling():
    """Ejemplo 4: Manejo de errores."""
    
    print("\n" + "="*70)
    print("EJEMPLO 4: Manejo de errores")
    print("="*70 + "\n")
    
    client = MultiServerMCPClient({
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        }
    })
    
    try:
        tools_dict = {t.name: t for t in await client.get_tools()}
        
        # Intentar con un Pokémon inválido
        print("🔍 Intentando recuperar Pokémon inválido: 'NotAPokemon'...\n")
        result = await tools_dict["retrieve_pokemon_context"].invoke(
            {"pokemon_name": "NotAPokemon"}
        )
        result_str = result if isinstance(result, str) else str(result)
        
        if not result_str or len(result_str) < 10:
            print("⚠️  Pokémon no encontrado (resultado vacío)")
            print("   Esto es esperado para nombres inválidos\n")
        else:
            print(f"📄 Resultado: {result_str[:100]}...\n")
        
        # Intentar herramienta inexistente
        print("🔍 Intentando invocar herramienta inexistente 'do_something_cool'...\n")
        if "do_something_cool" not in tools_dict:
            print("❌ Herramienta no existe")
            print("   Herramientas disponibles:")
            for name in sorted(tools_dict.keys()):
                print(f"   - {name}")
    
    except Exception as e:
        print(f"❌ Error capturado: {e}")
    
    finally:
        await client.close()


async def main():
    """Ejecuta todos los ejemplos."""
    
    import requests
    
    # Verificar que el servidor MCP está disponible
    try:
        response = requests.get(MCP_SERVER_URL, timeout=2)
        print(f"✅ Servidor MCP disponible en {MCP_SERVER_URL}")
    except Exception:
        print(f"❌ ERROR: Servidor MCP NO disponible en {MCP_SERVER_URL}")
        print("\nAsegúrate de ejecutar primero:")
        print("   python src/mcp_pokemon_server.py")
        print("\nEn otra terminal.")
        return
    
    # Ejecutar ejemplos
    try:
        await example_1_list_tools()
        await example_2_call_single_tool()
        await example_3_chained_tools()
        await example_4_error_handling()
        
        print("\n" + "="*70)
        print("✅ TODOS LOS EJEMPLOS COMPLETADOS EXITOSAMENTE")
        print("="*70)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupción del usuario")
    except Exception as e:
        print(f"\n\n❌ Error general: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
