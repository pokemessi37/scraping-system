"""
FROM python:3.10-slim

# Instalar Chrome y dependencias
RUN apt-get update && apt-get install -y \\
    wget \\
    gnupg \\
    unzip \\
    && wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add - \\
    && echo "deb http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google.list \\
    && apt-get update \\
    && apt-get install -y google-chrome-stable \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "main.py", "start-scheduler"]
"""

print("✅ Sistema Industrial de Scraping - Implementación Completa")
print("Ver documentación en artifacts adicionales")