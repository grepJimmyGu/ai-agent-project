# Shared Components

This directory contains shared components used across multiple phases of the AI agent system.

## 📁 Directory Structure

- **models/** - Pydantic models and data structures
- **utils/** - Utility functions and helpers
- **constants/** - Constants and configuration values

## 🔧 Key Components

### Models
- **ChunkMetadata**: Document chunk metadata structure
- **AgentState**: Agent state management TypedDict
- **VerificationResult**: Audit and verification results
- **EvaluationResult**: Comprehensive evaluation metrics
- **AdversarialPrompt**: Red team testing structures

### Utils
- **Data Processing**: Common data manipulation functions
- **Validation**: Input validation and sanitization
- **Formatting**: Output formatting and presentation
- **Error Handling**: Common error handling utilities

### Constants
- **API Endpoints**: External service endpoints
- **Configuration Values**: Default settings and parameters
- **Error Messages**: Standardized error messages
- **Status Codes**: System status and error codes

## 📋 Implementation Guidelines

- Keep models simple and focused
- Use type hints for all functions
- Implement comprehensive error handling
- Document all public interfaces
- Follow consistent naming conventions
- Maintain backward compatibility
