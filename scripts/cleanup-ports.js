#!/usr/bin/env node

/**
 * Port Cleanup Utility
 * 
 * Kills processes running on development ports to prevent conflicts
 * when starting the unified development server.
 */

const { exec } = require('child_process');
const chalk = require('chalk');

// Common development ports that might conflict
const DEVELOPMENT_PORTS = [
  3000, // React development server
  3001, // Browser logging server  
  8000, // Django development server
  5432, // PostgreSQL (if running locally)
  8080  // Alternative web server port
];

/**
 * Kill process on a specific port (Windows)
 */
function killPortWindows(port) {
  return new Promise((resolve) => {
    exec(`netstat -ano | findstr :${port}`, (error, stdout) => {
      if (error || !stdout.trim()) {
        resolve({ port, killed: false, reason: 'No process found' });
        return;
      }

      const lines = stdout.trim().split('\n');
      const pids = new Set();
      
      lines.forEach(line => {
        const parts = line.trim().split(/\s+/);
        const pid = parts[parts.length - 1];
        if (pid && pid !== '0') {
          pids.add(pid);
        }
      });

      if (pids.size === 0) {
        resolve({ port, killed: false, reason: 'No PID found' });
        return;
      }

      // Kill all PIDs for this port
      const pidArray = Array.from(pids);
      let killedCount = 0;

      pidArray.forEach(pid => {
        exec(`taskkill /F /PID ${pid}`, (killError) => {
          killedCount++;
          if (killedCount === pidArray.length) {
            resolve({ 
              port, 
              killed: !killError, 
              pids: pidArray,
              reason: killError ? killError.message : `Killed ${pidArray.length} process(es)`
            });
          }
        });
      });
    });
  });
}

/**
 * Kill process on a specific port (Unix-like systems)
 */
function killPortUnix(port) {
  return new Promise((resolve) => {
    exec(`lsof -ti:${port}`, (error, stdout) => {
      if (error || !stdout.trim()) {
        resolve({ port, killed: false, reason: 'No process found' });
        return;
      }

      const pids = stdout.trim().split('\n').filter(pid => pid);
      
      if (pids.length === 0) {
        resolve({ port, killed: false, reason: 'No PID found' });
        return;
      }

      exec(`kill -9 ${pids.join(' ')}`, (killError) => {
        resolve({ 
          port, 
          killed: !killError, 
          pids,
          reason: killError ? killError.message : `Killed ${pids.length} process(es)`
        });
      });
    });
  });
}

/**
 * Kill process on port based on platform
 */
function killPort(port) {
  if (process.platform === 'win32') {
    return killPortWindows(port);
  } else {
    return killPortUnix(port);
  }
}

/**
 * Main cleanup function
 */
async function cleanup() {
  console.log(chalk.blue('🧹 Cleaning up development ports...'));
  console.log('');

  const results = await Promise.all(
    DEVELOPMENT_PORTS.map(port => killPort(port))
  );

  // Display results
  const killed = results.filter(r => r.killed);
  const notKilled = results.filter(r => !r.killed);

  if (killed.length > 0) {
    console.log(chalk.green('✅ Processes killed:'));
    killed.forEach(result => {
      console.log(`   Port ${result.port}: ${result.reason}`);
    });
    console.log('');
  }

  if (notKilled.length > 0) {
    console.log(chalk.grey('ℹ️  Ports already free:'));
    notKilled.forEach(result => {
      console.log(`   Port ${result.port}: ${result.reason}`);
    });
    console.log('');
  }

  console.log(chalk.green('🚀 Ready to start development services!'));
}

/**
 * Graceful error handling
 */
process.on('uncaughtException', (error) => {
  console.error(chalk.red(`❌ Cleanup failed: ${error.message}`));
  process.exit(1);
});

process.on('unhandledRejection', (reason) => {
  console.error(chalk.red(`❌ Cleanup failed: ${reason}`));
  process.exit(1);
});

// Run cleanup if called directly
if (require.main === module) {
  cleanup().catch(error => {
    console.error(chalk.red(`❌ Cleanup failed: ${error.message}`));
    process.exit(1);
  });
}

module.exports = { cleanup, killPort };