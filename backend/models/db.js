const mongoose = require('mongoose');
const dotenv = require('dotenv');

dotenv.config(); // Load environment variables

const mongoURI = process.env.MONGO_URI; // Ensure this variable is set in your .env file

const connectToDatabase = async () => {
    try {
        await mongoose.connect(mongoURI); // Connect to MongoDB
        console.log('Successfully connected to the MongoDB database.');
    } catch (error) {
        console.error('Error connecting to the database:', error);
        process.exit(1);
    }
};

module.exports = connectToDatabase;
