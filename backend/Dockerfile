# Build stage
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace

# Copy mvn wrapper + download deps to speed up rebuilds
COPY mvnw .
COPY .mvn .mvn
COPY pom.xml .

RUN chmod +x ./mvnw && ./mvnw -q -ntp dependency:go-offline

# copy source and build
COPY src src
RUN ./mvnw -q -DskipTests package

# Runtime stage
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app

# Copy the REAL jar (Spring Boot builds non-exec jars by default)
COPY --from=build /workspace/target/*.jar app.jar

EXPOSE 8080
ENTRYPOINT ["java","-jar","/app/app.jar"]
