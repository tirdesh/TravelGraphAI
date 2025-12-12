# Ollama Setup Guide

This guide will help you set up Ollama to run local LLM models for the Travel Planner knowledge graph generation.

## What is Ollama?

Ollama is a tool that runs large language models locally on your machine. The Travel Planner uses it instead of external APIs (like Gemini) to reduce costs and improve privacy.

## Installation (macOS)

### Step 1: Install Ollama

For macOS, install Ollama using Homebrew:

```bash
brew install ollama
```

Or download directly from the official website:
- Visit: https://ollama.ai/download
- Download the macOS installer
- Open the `.dmg` file and follow the installation wizard

### Step 2: Start Ollama Service

After installation, start the Ollama service:

```bash
ollama serve
```

This will start Ollama on `http://localhost:11434` (the default port).

**Note**: Keep this terminal window open while using the Travel Planner.

### Alternative: Run Ollama in Background

To run Ollama in the background (so you can close the terminal):

```bash
# Start Ollama as a background service
ollama serve &

# Or on macOS, you can use launchd (Ollama usually sets this up automatically)
# Check if it's running:
ps aux | grep ollama
```

## Download Required Model

The Travel Planner uses `qwen2.5:3b` by default. Download it:

```bash
ollama pull qwen2.5:3b
```

This will download the model (approximately 2-3 GB). Other models you can try:
- `llama3.2:3b` - Llama 3.2 3B
- `gemma2:2b` - Gemma 2 2B
- `smollm2:1.7b` - SmallLM2 1.7B
- `mistral` - Mistral 7B (larger, more capable)

## Verify Installation

Test that Ollama is working:

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Test a simple prompt
ollama run qwen2.5:3b "Hello, how are you?"
```

If you see a response, Ollama is working correctly!

## Using Ollama with Travel Planner

Once Ollama is running and the model is downloaded:

1. **Start Ollama** (if not already running):
   ```bash
   ollama serve
   ```

2. **Run your Travel Planner script**:
   ```bash
   python generate_large_kg.py
   ```

The script will automatically connect to Ollama at `http://localhost:11434`.

## Troubleshooting

### Error: "Cannot connect to Ollama"

**Solution 1**: Make sure Ollama service is running:
```bash
ollama serve
```

**Solution 2**: Check if Ollama is running on the correct port:
```bash
lsof -i :11434
```

**Solution 3**: Restart Ollama:
```bash
# Stop Ollama (Ctrl+C if running in foreground)
# Then start again
ollama serve
```

### Error: "Model not found"

**Solution**: Download the required model:
```bash
ollama pull qwen2.5:3b
```

### Ollama is Slow

**Possible causes:**
- Model is too large for your system
- Insufficient RAM
- First run (model needs to load into memory)

**Solutions:**
- Use a smaller model (e.g., `smollm2:1.7b`)
- Close other applications to free up RAM
- Wait for the model to load (first call is always slower)

### Check Available Models

List all downloaded models:
```bash
ollama list
```

### Check Ollama Status

Verify Ollama is working:
```bash
# Check if service is responding
curl http://localhost:11434/api/tags

# See running processes
ps aux | grep ollama
```

## Configuration in Travel Planner

The default model is configured in `travel.py`:

```python
def call_local_llm(prompt, model="qwen2.5:3b", temperature=0.2):
```

To use a different model, you can:
1. Change the default in the code, or
2. Pass a different model when calling the function

## Running Ollama on Startup (Optional)

To automatically start Ollama when your Mac boots:

1. Create a launch agent (Ollama usually sets this up automatically)
2. Or add to your shell profile (`.zshrc` or `.bash_profile`):
   ```bash
   # Start Ollama in background if not running
   if ! pgrep -x "ollama" > /dev/null; then
       ollama serve &
   fi
   ```

## System Requirements

- **RAM**: At least 8GB recommended (16GB+ for larger models)
- **Storage**: 5-10GB for models and dependencies
- **macOS**: 10.14+ (Mojave or later)

## Memory Management

### Do Unused Models Use RAM?

**No!** Unused models only consume **disk space**, not RAM (memory).

- **On Disk**: All downloaded models are stored (~1-5 GB each)
- **In RAM**: Only the **actively used model** is loaded into memory
- **Auto-unload**: Ollama automatically removes models from RAM after ~5 minutes of inactivity
- **Service Memory**: The Ollama service itself uses minimal memory (~20-50 MB)

### Check Current Memory Usage

```bash
# See which models are loaded in memory (if any)
ollama ps

# Check Ollama process memory usage
ps aux | grep ollama | grep -v grep

# Check disk space used by models
du -sh ~/.ollama/models
```

### Free Up Disk Space (Remove Unused Models)

If you want to remove models you don't use:

```bash
# List all downloaded models
ollama list

# Delete a specific model
ollama rm <model-name>

# Example: Remove a model you don't use
ollama rm gemma2:9b
```

**Note**: Removing models only frees disk space. It won't affect RAM usage since unused models aren't loaded anyway.

### Control Model Loading

- **Auto-unload** (default): Models unload after ~5 minutes of inactivity
- **Keep loaded**: Use `keep_alive=-1` in API calls to keep a model in memory
- **Unload immediately**: Use `keep_alive=0` to unload right after use

## Additional Resources

- Ollama Official Website: https://ollama.ai/
- Ollama Documentation: https://github.com/ollama/ollama
- Model Library: https://ollama.ai/library

## Quick Start Checklist

- [ ] Install Ollama (`brew install ollama`)
- [ ] Start Ollama service (`ollama serve`)
- [ ] Download the model (`ollama pull qwen2.5:3b`)
- [ ] Verify installation (`ollama run qwen2.5:3b "Hello"`)
- [ ] Run your Travel Planner script

---

**Note**: Keep the `ollama serve` terminal window open while running the Travel Planner, or set it up to run as a background service.

