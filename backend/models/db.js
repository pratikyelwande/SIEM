
const mongoose = require('mongoose');
const dotenv = require('dotenv');

dotenv.config();

const mongoURI = process.env.MONGO_URI;

const connectToDatabase = async () => {
    try {
        await mongoose.connect(mongoURI, {
            useNewUrlParser: true,
            useUnifiedTopology: true,
        });
        console.log('Successfully connected to the MongoDB database.');
    } catch (error) {
        console.error('Error connecting to the database:', error);
        process.exit(1);
    }
};
module.exports = connectToDatabase;
