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
        leaflet: {
          name: 'leaflet',
          chunks: 'async',
          test: /[\\/]node_modules[\\/](?:\.pnpm[\\/])?(?:leaflet|react-leaflet|@react-leaflet)/,
          priority: 30,
          enforce: true
        },
        recharts: {
          name: 'recharts',
          chunks: 'async',
          test: /[\\/]node_modules[\\/](?:\.pnpm[\\/])?(?:recharts|victory-vendor|d3-|lodash)/,
          priority: 25,
          enforce: true
        },
        // Mermaid lazy-loads every diagram type as its own chunk; fold them into one.
        mermaid: {
          name: 'mermaid',
          chunks: 'async',
          test: /[\\/]node_modules[\\/](?:\.pnpm[\\/])?(?:mermaid|@mermaid-js|cytoscape|katex|elkjs|dagre|cose-bilkent|khroma|langium|chevrotain|marked|dompurify)/,
          priority: 20,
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
