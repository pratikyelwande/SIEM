const dbName = "siem";
const appUser = "siem_app";
const appPassword = "siem_app_pwd";

db = db.getSiblingDB(dbName);

db.createUser({
    user: appUser,
    pwd: appPassword,
    roles: [
        { role: "readWrite", db: dbName }
    ]
});
