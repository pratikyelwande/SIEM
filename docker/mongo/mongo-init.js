// mongo-init.js -- runs during first container start
db = db.getSiblingDB('admin');
db.createUser({
    user: process.env.MONGO_INITDB_ROOT_USERNAME || 'siem',
    pwd: process.env.MONGO_INITDB_ROOT_PASSWORD || 'siem_pass',
    roles: [ { role: "root", db: "admin" } ]
});

db = db.getSiblingDB('siem');
db.createCollection('events');
db.createCollection('users');
db.users.createIndex({email:1},{unique:true});
