#!/usr/bin/env node

/**
 * Unified Development Server with Integrated Logging
 * 
 * This script starts all development services (Django, React, Docker) and 
 * aggregates their logs into a single, color-coded output stream.
 * 
 * Features:
 * - Unified timestamped logging from all services
 * - Browser console capture
 * - Interactive log filtering
 * - Graceful shutdown handling
 * - Performance monitoring
 */

const { spawn, exec } = require('child_process');
const express = require('express');
const cors = require('cors');
const chalk = require('chalk');
const path = require('path');
const fs = require('fs');
const readline = require('readline');

// Color scheme for different log sources
const colors = {
  django: chalk.blue,
  react: chalk.green,
  browser: chalk.yellow,
  docker: chalk.magenta,
  postgres: chalk.cyan,
  error: chalk.red.bold,
  warn: chalk.orange,
  info: chalk.blue,
  debug: chalk.grey,
  sql: chalk.cyan,
  api: chalk.green.bold,
  performance: chalk.magenta.bold
};

// Global state
let processes = [];
let logServer = null;
let currentLogLevel = 'info';
let logFilters = [];
let stats = {
  requests: 0,
  errors: 0,
  startTime: Date.now()
};

// Interactive commands
const commands = {
  ':filter': (pattern) => {
    if (!pattern) {
      logFilters = [];
      log('system', 'Cleared all filters');
    } else {
      logFilters = [pattern];
      log('system', `Filtering logs for: ${pattern}`);
    }
  },
  ':level': (level) => {
    const levels = ['debug', 'info', 'warn', 'error'];
    if (levels.includes(level)) {
      currentLogLevel = level;
      log('system', `Log level set to: ${level}`);
    } else {
      log('system', `Invalid level. Use: ${levels.join(', ')}`);
    }
  },
  ':clear': () => {
    console.clear();
    log('system', 'Screen cleared');
  },
  ':stats': () => {
    const uptime = Math.round((Date.now() - stats.startTime) / 1000);
    log('system', `Stats - Uptime: ${uptime}s, Requests: ${stats.requests}, Errors: ${stats.errors}`);
  },
  ':help': () => {
    log('system', 'Commands: :filter <pattern>, :level <debug|info|warn|error>, :clear, :stats, :help, :quit');
  },
  ':quit': () => {
    log('system', 'Shutting down...');
    shutdown();
  }
};

/**
 * Enhanced logging function with filtering and formatting
 */
function log(source, message, level = 'info', data = null) {
  // Check log level
  const levels = { debug: 0, info: 1, warn: 2, error: 3 };
  if (levels[level] < levels[currentLogLevel]) {
    return;
  }

  // Apply filters
  if (logFilters.length > 0) {
    const matchesFilter = logFilters.some(filter => 
      message.toLowerCase().includes(filter.toLowerCase()) ||
      source.toLowerCase().includes(filter.toLowerCase())
    );
    if (!matchesFilter) return;
  }

  const timestamp = new Date().toISOString().slice(11, 23);
  const colorFn = colors[source] || colors[level] || chalk.white;
  const prefix = colorFn(`[${timestamp}] [${source.toUpperCase()}]`);

  // Special formatting for different message types
  let formattedMessage = message;
  
  if (message.includes('GET') || message.includes('POST')) {
    formattedMessage = colors.api(message);
    stats.requests++;
  }
  
  if (message.includes('SELECT') || message.includes('INSERT') || message.includes('UPDATE')) {
    formattedMessage = colors.sql(formatSQL(message));
  }
  
  if (level === 'error') {
    formattedMessage = colors.error(message);
    stats.errors++;
  }

  if (message.includes('ms') && source === 'django') {
    formattedMessage = colors.performance(message);
  }

  console.log(`${prefix} ${formattedMessage}`);
  
  // Log additional data if provided
  if (data && typeof data === 'object') {
    console.log(`${prefix} ${chalk.grey(JSON.stringify(data, null, 2))}`);
  }
}

/**
 * Format SQL queries for better readability
 */
function formatSQL(sql) {
  return sql
    .replace(/SELECT/gi, chalk.keyword('SELECT'))
    .replace(/FROM/gi, chalk.keyword('FROM'))
    .replace(/WHERE/gi, chalk.keyword('WHERE'))
    .replace(/AND/gi, chalk.keyword('AND'))
    .replace(/OR/gi, chalk.keyword('OR'))
    .replace(/ORDER BY/gi, chalk.keyword('ORDER BY'))
    .replace(/GROUP BY/gi, chalk.keyword('GROUP BY'))
    .replace(/LIMIT/gi, chalk.keyword('LIMIT'));
}

/**
 * Start browser console capture server
 */
function startBrowserLogServer() {
  const app = express();
  app.use(cors());
  app.use(express.json());

  app.post('/browser-log', (req, res) => {
    const { type, message, timestamp, component, url } = req.body;
    
    let logMessage = message;
    if (component) logMessage = `[${component}] ${logMessage}`;
    if (url) logMessage += ` (${url})`;
    
    log('browser', logMessage, type === 'error' ? 'error' : 'info');
    res.status(200).json({ received: true });
  });

  app.post('/browser-network', (req, res) => {
    const { method, url, status, responseTime } = req.body;
    const statusColor = status >= 400 ? 'error' : status >= 300 ? 'warn' : 'info';
    log('browser', `${method} ${url} ${status} (${responseTime}ms)`, statusColor);
    res.status(200).json({ received: true });
  });

  logServer = app.listen(3001, () => {
    log('system', 'Browser log server started on port 3001');
  });
}

/**
 * Start Django development server
 */
function startDjango() {
  return new Promise((resolve, reject) => {
    log('system', 'Starting Django development server...');
    
    const django = spawn('python', ['manage.py', 'runserver', '--verbosity=2'], {
      cwd: path.join(__dirname, '..', 'api'),
      env: { ...process.env, PYTHONUNBUFFERED: '1', DJANGO_LOG_LEVEL: 'DEBUG' }
    });

    django.stdout.on('data', (data) => {
      const lines = data.toString().split('\n').filter(line => line.trim());
      lines.forEach(line => {
        if (line.includes('Starting development server')) {
          log('django', line, 'info');
          resolve(django);
        } else if (line.includes('GET') || line.includes('POST')) {
          // Parse Django request logs
          const match = line.match(/(\w+)\s+(\/[^\s]*)\s+HTTP\/[\d.]+"\s+(\d+)\s+(\d+)/);
          if (match) {
            const [, method, url, status, size] = match;
            const level = status >= 400 ? 'error' : status >= 300 ? 'warn' : 'info';
            log('django', `${method} ${url} ${status} (${size} bytes)`, level);
          } else {
            log('django', line, 'info');
          }
        } else if (line.includes('SELECT') || line.includes('INSERT') || line.includes('UPDATE')) {
          log('django', line, 'debug');
        } else if (line.toLowerCase().includes('error')) {
          log('django', line, 'error');
        } else {
          log('django', line, 'debug');
        }
      });
    });

    django.stderr.on('data', (data) => {
      const lines = data.toString().split('\n').filter(line => line.trim());
      lines.forEach(line => {
        if (line.toLowerCase().includes('error')) {
          log('django', line, 'error');
        } else {
          log('django', line, 'warn');
        }
      });
    });

    django.on('error', (err) => {
      log('django', `Failed to start: ${err.message}`, 'error');
      reject(err);
    });

    processes.push(django);
    
    // Resolve after 3 seconds if no explicit start message
    setTimeout(() => resolve(django), 3000);
  });
}

/**
 * Start React development server
 */
function startReact() {
  return new Promise((resolve, reject) => {
    log('system', 'Starting React development server...');
    
    const react = spawn('npm', ['start'], {
      cwd: path.join(__dirname, '..', 'frontend'),
      env: { 
        ...process.env, 
        BROWSER: 'none',
        FORCE_COLOR: 'true',
        REACT_APP_UNIFIED_LOGGING: 'true'
      }
    });

    react.stdout.on('data', (data) => {
      const lines = data.toString().split('\n').filter(line => line.trim());
      lines.forEach(line => {
        if (line.includes('webpack compiled')) {
          log('react', line, 'info');
          resolve(react);
        } else if (line.includes('Failed to compile')) {
          log('react', line, 'error');
        } else if (line.includes('Warning')) {
          log('react', line, 'warn');
        } else if (line.includes('Local:') || line.includes('Network:')) {
          log('react', line, 'info');
        } else if (line.trim()) {
          log('react', line, 'debug');
        }
      });
    });

    react.stderr.on('data', (data) => {
      const lines = data.toString().split('\n').filter(line => line.trim());
      lines.forEach(line => {
        if (line.toLowerCase().includes('error')) {
          log('react', line, 'error');
        } else {
          log('react', line, 'warn');
        }
      });
    });

    react.on('error', (err) => {
      log('react', `Failed to start: ${err.message}`, 'error');
      reject(err);
    });

    processes.push(react);
    
    // Resolve after 10 seconds if no explicit compile message
    setTimeout(() => resolve(react), 10000);
  });
}

/**
 * Start Docker services
 */
function startDocker() {
  return new Promise((resolve, reject) => {
    // Check if docker-compose.yml exists
    const dockerComposePath = path.join(__dirname, '..', 'docker-compose.yml');
    if (!fs.existsSync(dockerComposePath)) {
      log('system', 'No docker-compose.yml found, skipping Docker services');
      resolve(null);
      return;
    }

    log('system', 'Starting Docker services...');
    
    const docker = spawn('docker-compose', ['up', '--build'], {
      cwd: path.join(__dirname, '..'),
      env: { ...process.env, COMPOSE_ANSI: 'always' }
    });

    docker.stdout.on('data', (data) => {
      const lines = data.toString().split('\n').filter(line => line.trim());
      lines.forEach(line => {
        // Parse Docker service logs
        const serviceMatch = line.match(/^([a-zA-Z0-9_-]+)\s*\|\s*(.+)$/);
        if (serviceMatch) {
          const [, service, message] = serviceMatch;
          const source = service.includes('postgres') ? 'postgres' : 'docker';
          
          if (message.toLowerCase().includes('ready to accept connections')) {
            log(source, message, 'info');
            resolve(docker);
          } else if (message.toLowerCase().includes('error')) {
            log(source, message, 'error');
          } else {
            log(source, message, 'debug');
          }
        } else if (line.trim()) {
          log('docker', line, 'debug');
        }
      });
    });

    docker.stderr.on('data', (data) => {
      const lines = data.toString().split('\n').filter(line => line.trim());
      lines.forEach(line => {
        log('docker', line, 'warn');
      });
    });

    docker.on('error', (err) => {
      log('docker', `Failed to start: ${err.message}`, 'error');
      reject(err);
    });

    processes.push(docker);
    
    // Resolve after 15 seconds if no explicit ready message
    setTimeout(() => resolve(docker), 15000);
  });
}

/**
 * Setup interactive command input
 */
function setupInteractiveInput() {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
    prompt: ''
  });

  rl.on('line', (input) => {
    const trimmed = input.trim();
    if (trimmed.startsWith(':')) {
      const [command, ...args] = trimmed.split(' ');
      const handler = commands[command];
      if (handler) {
        handler(args.join(' '));
      } else {
        log('system', `Unknown command: ${command}. Type :help for available commands`);
      }
    }
  });

  // Don't show prompt by default
  process.stdin.setRawMode(false);
}

/**
 * Graceful shutdown handler
 */
function shutdown() {
  log('system', 'Initiating graceful shutdown...');
  
  // Close browser log server
  if (logServer) {
    logServer.close();
    log('system', 'Browser log server closed');
  }

  // Kill all child processes
  processes.forEach((proc, index) => {
    if (!proc.killed) {
      proc.kill('SIGTERM');
      log('system', `Terminated process ${index + 1}`);
    }
  });

  // Force exit after 5 seconds
  setTimeout(() => {
    log('system', 'Force exit after timeout');
    process.exit(0);
  }, 5000);

  process.exit(0);
}

/**
 * Main execution
 */
async function main() {
  console.clear();
  log('system', 'Starting GIS Data Platform Development Environment');
  log('system', 'Interactive commands: :filter, :level, :clear, :stats, :help, :quit');
  log('system', '━'.repeat(80));

  try {
    // Start browser log server first
    startBrowserLogServer();

    // Start all services
    await Promise.all([
      startDjango().catch(err => log('system', `Django start failed: ${err.message}`, 'error')),
      startReact().catch(err => log('system', `React start failed: ${err.message}`, 'error')),
      startDocker().catch(err => log('system', `Docker start failed: ${err.message}`, 'error'))
    ]);

    log('system', '🚀 All services started successfully!');
    log('system', '   Frontend: http://localhost:3000');
    log('system', '   Backend:  http://localhost:8000');
    log('system', '   Logs:     Port 3001 (internal)');
    log('system', '━'.repeat(80));

    // Setup interactive input
    setupInteractiveInput();

  } catch (error) {
    log('system', `Startup failed: ${error.message}`, 'error');
    shutdown();
  }
}

// Handle process signals
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
process.on('uncaughtException', (err) => {
  log('system', `Uncaught exception: ${err.message}`, 'error');
  shutdown();
});

// Start the development environment
if (require.main === module) {
  main();
}

module.exports = { log, colors, stats };