const mongoose = require('mongoose');

const UserSchema = new mongoose.Schema({
  name: { type: String, required: true },
  email: { type: String, required: true, unique: true },
  password: { type: String }, // Make password optional
  googleId: { type: String, unique: true, sparse: true } // Add sparse: true
});


module.exports = mongoose.model('User', UserSchema);
