#!/usr/bin/env python3
"""
Script de setup para Pokémon AgentKit con MCP.

Este script:
1. Verifica requisitos (Python 3.10+)
2. Crea entorno virtual
3. Instala dependencias
4. Configura variables de entorno
5. Verifica conexión con APIs
"""

import os
import sys
import subprocess
from pathlib import Path
import platform

PROJECT_ROOT = Path(__file__).resolve().parent
VENV_DIR = PROJECT_ROOT / ".venv"


def print_header(text):
    """Imprime un encabezado formateado."""
    width = 70
    print(f"\n{'='*width}")
    print(f"  {text}")
    print(f"{'='*width}")


def print_step(text, emoji="📝"):
    """Imprime un paso del proceso."""
    print(f"\n{emoji} {text}")


def print_success(text):
    """Imprime un mensaje de éxito."""
    print(f"✅ {text}")


def print_error(text):
    """Imprime un error."""
    print(f"❌ {text}")


def print_warning(text):
    """Imprime una advertencia."""
    print(f"⚠️  {text}")


def run_command(cmd, description):
    """Ejecuta un comando y muestra el resultado."""
    print_step(description)
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print_success(description)
            return True
        else:
            print_error(f"Error: {result.stderr}")
            return False
    except Exception as e:
        print_error(f"Excepción: {e}")
        return False


def check_python_version():
    """Verifica que Python sea 3.10+"""
    print_step("Verificando versión de Python", "🐍")
    
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print_error(f"Python 3.10+ requerido. Tienes: {version.major}.{version.minor}")
        return False
    
    print_success(f"Python {version.major}.{version.minor}.{version.micro}")
    return True


def create_virtualenv():
    """Crea entorno virtual."""
    print_step("Creando entorno virtual", "🔧")
    
    if VENV_DIR.exists():
        print_warning("Entorno virtual ya existe")
        return True
    
    try:
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
        print_success("Entorno virtual creado")
        return True
    except Exception as e:
        print_error(f"No se pudo crear entorno virtual: {e}")
        return False


def get_pip_command():
    """Obtiene el comando pip según el SO."""
    if platform.system() == "Windows":
        return str(VENV_DIR / "Scripts" / "pip.exe")
    else:
        return str(VENV_DIR / "bin" / "pip")


def install_requirements():
    """Instala dependencias."""
    print_step("Instalando dependencias", "📦")
    
    pip_cmd = get_pip_command()
    requirements_file = PROJECT_ROOT / "requirements.txt"
    
    if not requirements_file.exists():
        print_error(f"No se encontró {requirements_file}")
        return False
    
    try:
        subprocess.run(
            [pip_cmd, "install", "-r", str(requirements_file)],
            check=True,
            capture_output=True
        )
        print_success("Dependencias instaladas")
        return True
    except Exception as e:
        print_error(f"Error instalando dependencias: {e}")
        return False


def setup_env_file():
    """Configura archivo .env."""
    print_step("Configurando archivo .env", "⚙️")
    
    env_file = PROJECT_ROOT / ".env"
    env_example = PROJECT_ROOT / ".env.example"
    
    if env_file.exists():
        print_warning(".env ya existe")
        return True
    
    if env_example.exists():
        # Copiar desde .env.example
        print("Creando .env desde .env.example...")
        with open(env_example, 'r') as src:
            content = src.read()
        
        with open(env_file, 'w') as dst:
            dst.write(content)
        
        print_success(".env creado")
        
        # Solicitar API Key
        print("\n" + "="*70)
        print_warning("Por favor, configura tu OPENAI_API_KEY")
        print("="*70)
        print("""
1. Obtén una API Key en: https://platform.openai.com/api-keys
2. Abre: .env
3. Reemplaza: OPENAI_API_KEY=sk-...
4. Guarda el archivo
        """)
        return True
    else:
        print_error("No se encontró .env.example")
        return False


def check_network():
    """Verifica conectividad a OpenAI."""
    print_step("Verificando conectividad", "🌐")
    
    try:
        import requests
        response = requests.get("https://api.openai.com", timeout=3)
        print_success("Conectividad a OpenAI OK")
        return True
    except Exception as e:
        print_warning(f"No se pudo verificar OpenAI: {e}")
        return True  # No es fatal


def main():
    """Función principal del setup."""
    
    print_header("🐉 POKÉMON AGENTKIT - SETUP")
    
    steps = [
        ("Verificar Python", check_python_version),
        ("Crear entorno virtual", create_virtualenv),
        ("Instalar dependencias", install_requirements),
        ("Configurar .env", setup_env_file),
        ("Verificar conectividad", check_network),
    ]
    
    completed = 0
    for description, step_func in steps:
        if step_func():
            completed += 1
        else:
            print_error(f"Falló: {description}")
            print("\n⚠️  El setup se detuvo. Intenta resolver el error anterior.")
            return False
    
    # Mostrar resultado final
    print_header("✅ SETUP COMPLETADO")
    
    if platform.system() == "Windows":
        activate_cmd = f".\\{VENV_DIR.name}\\Scripts\\Activate.ps1"
    else:
        activate_cmd = f"source {VENV_DIR}/.venv/bin/activate"
    
    print(f"""
Pasos siguientes:

1. Activa el entorno virtual:
   {activate_cmd}

2. Edita .env y configura OPENAI_API_KEY:
   - Obtén clave en: https://platform.openai.com/api-keys
   - Reemplaza en .env: OPENAI_API_KEY=sk-...

3. Inicia el servidor MCP (Terminal 1):
   python src/mcp_pokemon_server.py

4. Ejecuta el cliente (Terminal 2):
   python src/main_mcp.py

5. Ver ejemplos:
   python src/examples_mcp.py

¿Necesitas ayuda?
- Lee: README_MCP.md
- Ejecuta: python QUICKSTART.py
- Inspecciona: https://modelcontextprotocol.io

¡Listo para usar! 🚀
    """)
    
    return True


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupción del usuario")
        sys.exit(1)
    except Exception as e:
        print_error(f"Error inesperado: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
