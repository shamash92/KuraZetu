const path = require('path');

const { WebpackManifestPlugin } = require('webpack-manifest-plugin');
const { CleanWebpackPlugin } = require('clean-webpack-plugin');
const Dotenv = require('dotenv-webpack');

module.exports = {
  entry: './src/index.jsx',

  output: {
    path: path.resolve(__dirname, './static/ui'),
    filename: '[name].[contenthash].js'
  },
  resolve: {
    alias: { '@': path.resolve(__dirname) },
    extensions: ['.js', '.jsx', '.json', '.ts', '.tsx']
  },
  module: {
    rules: [
      {
        test: /\.(js|jsx|ts|tsx)$/,
        exclude: /node_modules/,
        use: {
          loader: 'babel-loader',
          options: {
            configFile: path.resolve(__dirname, '.babelrc')
          }
        }
      },
      {
        test: /\.css$/,
        use: ['style-loader', 'css-loader', 'postcss-loader']
      }
    ]
  },
  optimization: {
    splitChunks: {
      cacheGroups: {
        // Mermaid lazy-loads every diagram type as its own chunk; fold them into one.
        mermaid: {
          name: 'mermaid',
          chunks: 'async',
          test: /[\\/]node_modules[\\/]/,
          enforce: true
        }
      }
    }
  },
  watchOptions: {
    ignored: ['**/node_modules/**', '**/static/**']
  },
  plugins: [
    new WebpackManifestPlugin({
      fileName: 'manifest.json',
      publicPath: '/'
    }),
    new Dotenv(),
    new CleanWebpackPlugin()
  ]
};
