const mongoose = require('mongoose');

const userSchema = new mongoose.Schema({
    name: { type: String, required: true },
    email: { type: String, required: true, unique: true },
    password: { type: String, required: false }, // Optional for Google users
    googleId: { type: String, required: false } // New field for Google ID
});

const User = mongoose.model('User', userSchema);

module.exports = User;
