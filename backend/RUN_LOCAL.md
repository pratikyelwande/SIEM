Markdown# 🔬 The SIEM Backend Setup: Dockerized MongoDB and Spring Boot

> A guide for establishing communication between a Java 21 Spring Boot application on the host machine and an authenticated MongoDB instance running solely inside Docker. No host-side ambiguity permitted.

## ⚙️ System Architecture

The topology is aggressively simple: Host talks to Docker ports, Spring Boot is blissfully unaware that its database lives inside a pristine little box.

```mermaid
graph TD
    A[Host Machine] --> B(Spring Boot Backend: Java 21, Port 8080)
    A --> C(Docker Daemon)
    C --> D(MongoDB Container: Port 27017, Auth Enabled)
    B --> D
    style D fill:#f9f,stroke:#333
    style B fill:#ccf,stroke:#333
🛑 PrerequisitesJava 21Bashjava -version
DockerBashdocker --version
Docker RunningBashdocker ps
MavenNot required (project uses ./mvnw).Step 1: Start MongoDB in DockerMongoDB runs with authentication enabled and a dedicated application user.Bashdocker run -d \
--name siem-mongo \
-p 27017:27017 \
-e MONGO_INITDB_ROOT_USERNAME=root \
-e MONGO_INITDB_ROOT_PASSWORD=rootpassword \
-e MONGO_DB_NAME=siem \
-e MONGO_APP_USERNAME=siem_app \
-e MONGO_APP_PASSWORD=siem_app_pwd \
mongo:6.0
Verify MongoDB Container:Bashdocker ps
Step 2: Verify MongoDB AuthenticationConnect inside the container to ensure the credentials actually work.Connect inside the container:Bashdocker exec -it siem-mongo mongosh \
-u siem_app \
-p siem_app_pwd \
--authenticationDatabase siem \
siem
Verify authentication:JavaScriptdb.runCommand({ connectionStatus: 1 })
// Look for "authenticated": 1.0
Exit shell:JavaScriptexit
Step 3: Application ConfigurationThe backend uses a single configuration file.📄 src/main/resources/application.propertiesPropertiesserver.port=8080

# --- MongoDB Connection ---
spring.data.mongodb.host=localhost
spring.data.mongodb.port=27017
spring.data.mongodb.database=siem
spring.data.mongodb.username=siem_app
spring.data.mongodb.password=siem_app_pwd
spring.data.mongodb.authentication-database=siem

# --- Security ---
security.jwt.secret=static-jwt-secret-change-later
security.jwt.expiration-ms=86400000

management.endpoints.web.exposure.include=*
✅ No application-dev.properties✅ No deprecated MongoDB properties✅ No local MongoDB installationStep 4: Run Spring Boot ApplicationNavigate to Backend Directory:Bashcd ~/Desktop/SIEM/backend
Run Using Maven Wrapper (Recommended):Bashchmod +x mvnw
./mvnw spring-boot:run
OR Build JAR and Run:Bash./mvnw clean package
java -jar target/backend-0.0.1-SNAPSHOT.jar
Step 5: Verify Application StartupLook for logs like:PlaintextStarted BackendApplication in X.XXX seconds
Tomcat started on port 8080
MongoClient successfully connected to server localhost:27017
Step 6: Test API EndpointsSignup Endpoint:Bashcurl -X POST http://localhost:8080/auth/signup \
-H "Content-Type: application/json" \
-d '{
"email": "test@example.com",
"password": "pass12345",
"name": "Test User"
}'
Expected Response:JSON{
"message": "User created successfully"
}
Step 7: Verify Data in MongoDBAccess the container:Bashdocker exec -it siem-mongo mongosh \
-u siem_app \
-p siem_app_pwd \
--authenticationDatabase siem \
siem
Query the data:JavaScriptdb.users.find().pretty()
🌐 Application EndpointsServiceMethodPathBackend APIN/Ahttp://localhost:8080Health CheckGET/actuator/healthSignupPOST/auth/signupLoginPOST/auth/login⚠️ Common Errors & Fixes1. MongoDB UnauthorizedCause: Wrong credentials or auth DB.Fix: Ensure application.properties matches:Username: siem_appPassword: siem_app_pwdAuth DB: siem2. MongoDB Not ConnectingCheck Docker:Bashdocker ps
docker logs siem-mongo
3. Port 8080 Already in UseFix: Run on a different port:Bash./mvnw spring-boot:run -Dspring-boot.run.arguments=--server.port=8081
✅ Current Status✔ MongoDB secured and running in Docker✔ Spring Boot connects with authentication✔ Signup works✔ Data persists✔ Clean configuration✔ No local MongoDB dependency