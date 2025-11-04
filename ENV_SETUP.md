# Environment Variables Setup

This project uses a `.env` file to manage environment variables, especially API keys. This allows you to set your API keys once without needing to pass them as command-line arguments every time.

## Quick Setup

### 1. Create `.env` File

The `.env` file has been created at the project root with your OpenAI API key:

```
ai-agent-project/
├── .env                    # ✅ Your API keys are here
├── env.template            # Template for reference
└── scripts/
    └── ...
```

### 2. Verify Setup

Test that the environment variables are loaded:

```bash
cd ai-agent-project
python3 scripts/ba_rag_tool.py --query "What symbols are in the database?" --tool sql
```

If you see the SQL results without any API key errors, the setup is working! 🎉

## How It Works

All scripts automatically load environment variables from the `.env` file using `python-dotenv`. The `.env` file is:

- ✅ **Loaded automatically** by all scripts
- ✅ **Ignored by git** (already in `.gitignore`)
- ✅ **Secure** - never committed to version control

## Current Configuration

Your `.env` file contains:

```bash
OPENAI_API_KEY=sk-proj-...
OPENAI_MODEL=gpt-4o
OPENAI_MODEL_MINI=gpt-4o-mini
```

## Updating Your API Key

To update your API key, simply edit the `.env` file:

```bash
# Edit .env file
nano .env  # or use your preferred editor

# Update the OPENAI_API_KEY value
OPENAI_API_KEY=your_new_api_key_here
```

No need to restart anything - the next script run will use the new key.

## Scripts That Use Environment Variables

The following scripts automatically load from `.env`:

- ✅ `ba_rag_tool.py` - Business Analyst RAG tool
- ✅ `enrich_chunks.py` - Chunk enrichment script
- ✅ `example_agent_integration.py` - Agent integration example

## Using Environment Variables Directly (Alternative)

If you prefer to use shell environment variables instead of `.env` file:

```bash
# In your shell profile (~/.zshrc, ~/.bashrc, etc.)
export OPENAI_API_KEY="sk-proj-..."

# Or for a single session
export OPENAI_API_KEY="sk-proj-..."
python3 scripts/ba_rag_tool.py --query "..."
```

**Note:** Environment variables set in your shell take precedence over `.env` file values.

## Security Best Practices

1. ✅ **Never commit `.env` files** - Already in `.gitignore`
2. ✅ **Use different keys for development/production**
3. ✅ **Rotate keys periodically**
4. ✅ **Share `env.template` instead of `.env`** - Template shows structure without secrets

## Troubleshooting

### API Key Not Found Error

If you see: `OPENAI_API_KEY not set`

1. Check that `.env` file exists in `ai-agent-project/`
2. Verify the file contains `OPENAI_API_KEY=...`
3. Make sure `python-dotenv` is installed: `pip install python-dotenv`

### Still Getting Errors

You can still pass API key via command line:

```bash
python3 scripts/ba_rag_tool.py --query "..." --api-key "sk-proj-..."
```

Or set it as an environment variable:

```bash
export OPENAI_API_KEY="sk-proj-..."
python3 scripts/ba_rag_tool.py --query "..."
```


