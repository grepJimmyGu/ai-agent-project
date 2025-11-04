#!/bin/bash
# Script to create GitHub repository and push code

set -e

REPO_NAME="ai-agent-project"
GITHUB_USER="jimmygu"

echo "🚀 Setting up GitHub repository for $REPO_NAME"
echo ""

# Check if GitHub CLI is installed
if command -v gh &> /dev/null; then
    echo "✅ GitHub CLI found. Creating repository..."
    gh repo create $REPO_NAME --public --source=. --remote=origin --push
    echo ""
    echo "✅ Repository created and code pushed!"
    echo "📍 Repository URL: https://github.com/$GITHUB_USER/$REPO_NAME"
else
    echo "⚠️  GitHub CLI not found."
    echo ""
    echo "Please choose one of these options:"
    echo ""
    echo "Option 1: Install GitHub CLI and run this script again"
    echo "  brew install gh"
    echo "  gh auth login"
    echo "  ./setup_github.sh"
    echo ""
    echo "Option 2: Create repository manually on GitHub"
    echo "  1. Go to https://github.com/new"
    echo "  2. Repository name: $REPO_NAME"
    echo "  3. Description: Advanced agentic RAG system with multi-agent reasoning engine"
    echo "  4. Choose Public or Private"
    echo "  5. DO NOT initialize with README, .gitignore, or license"
    echo "  6. Click 'Create repository'"
    echo ""
    echo "  7. Then run these commands:"
    echo "     git remote add origin https://github.com/$GITHUB_USER/$REPO_NAME.git"
    echo "     git branch -M main"
    echo "     git push -u origin main"
    echo ""
fi

