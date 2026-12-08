# Backup Recoverability Agent

An AI-powered prototype that checks whether a database backup is ready for recovery by combining backup-specific status data from Oracle Database with recovery guidance indexed from reference documents.

The project is built using Oracle IAT SDKs and provides a simple FastAPI-based chat interface for interacting with the agent.

## Overview

A backup job showing `SUCCESS` does not always guarantee that the backup can actually be restored.

This prototype evaluates backup recoverability using four checks:

1. Backup files are available.
2. Required transaction logs are available.
3. The required encryption key or wallet is accessible.
4. The database version is compatible.

The backup is marked as `RECOVERABLE` only when all four checks pass.

If any check fails or is unknown, the result is `NOT RECOVERABLE` for that assessment.

## Important Prototype Limitation

The current project is a prototype.

The four recoverability checks are represented as status flags stored in Oracle Database. The agent reads these stored values but does not independently inspect:

- physical backup files,
- redo or archive log inventories,
- encryption key services,
- wallets,
- or database version compatibility matrices.

In a production implementation, these status values would be populated automatically by real backup validation, monitoring, key management, and compatibility-checking services.

## Architecture

The solution contains four main parts:

```text
User
  |
  v
FastAPI Chat Application
  |
  v
Oracle IAT Agent
  |
  +-----------------------------+
  |                             |
  v                             v
Backup Status Tool        Knowledge Search Tool
  |                             |
  v                             v
Oracle Database           Indexed Recovery Guidance
  |                             |
  +-------------+---------------+
                |
                v
      Recoverability Decision
                |
                v
     RECOVERABLE / NOT RECOVERABLE
```

## Agent Tools

The agent currently uses two tools.

### `check_backup_recoverability`

Reads the backup record from Oracle Database and checks the stored recoverability status fields.

The four fields are:

```text
BACKUP_FILE_AVAILABLE
TRANSACTION_LOGS_AVAILABLE
ENCRYPTION_KEY_AVAILABLE
DATABASE_VERSION_COMPATIBLE
```

For the prototype:

```text
1 = PASS
0 = FAIL
```

The agent applies the rule:

```text
All four checks PASS
        |
        v
   RECOVERABLE
```

If one or more checks fail:

```text
One or more checks FAIL
        |
        v
 NOT RECOVERABLE
```

### `search_backup_knowledge`

Searches the indexed recovery guidance documents and retrieves relevant information for questions about backup recovery.

This allows the agent to explain not only the result, but also the recovery rules behind the result.

## Knowledge Base

The project currently uses four fictional training documents.

These documents are created only for demonstration and learning purposes. They are not official Oracle documentation or approved production guidance.

### Backup Recovery Readiness Policy

Defines the overall recoverability rule.

It explains that a backup is considered recoverable only when all required checks pass.

### Redo and Transaction Log Requirements

Explains transaction-log completeness.

All required logs between the backup point and the requested recovery point must be available without gaps.

### Encryption Wallet and Key Access Procedure

Explains how encryption-key or wallet availability should be evaluated.

The correct key or wallet must be accessible to the authorized recovery process without exposing the actual secret.

### Database Version Compatibility Guide

Explains how source and target database versions should be evaluated for compatibility before recovery.

## Knowledge Ingestion

The source PDFs are processed using reviewed page-by-page JSON files.

The ingestion flow performs validation before indexing.

The custom parser validates:
