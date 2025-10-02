# Use an official Node runtime as a parent image
FROM node:18-alpine

# Install curl for health checks
RUN apk add --no-cache curl

# Set the working directory in the container
WORKDIR /app

# Copy package.json and package-lock.json
COPY package*.json ./

# Install dependencies (using npm install to generate new lock file)
RUN npm install --legacy-peer-deps

# Copy the rest of the application source code
COPY . .

# Expose port 3000
EXPOSE 3000

# Add entrypoint script
COPY entrypoint.sh /app/
RUN chmod +x /app/entrypoint.sh

# Command to run the app
ENTRYPOINT ["/app/entrypoint.sh"]