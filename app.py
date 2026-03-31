from flask import Flask, render_template, request, redirect, url_for, jsonify
from models import db, Post, Category, Tag, Comment
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField
from wtforms.validators import DataRequired, Optional
from sqlalchemy import text


# Initialize Flask app
app = Flask(__name__)

# Configuration
app.config['SECRET_KEY'] = 'mysecret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///blog.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db.init_app(app)


# Create tables
with app.app_context():
    db.create_all()


def ensure_schema_compatibility():
    """Add missing columns for older SQLite databases without wiping data."""
    with app.app_context():
        columns = {
            row[1]
            for row in db.session.execute(text("PRAGMA table_info(post)")).fetchall()
        }
        if "views" not in columns:
            db.session.execute(text("ALTER TABLE post ADD COLUMN views INTEGER DEFAULT 0"))
        if "category_id" not in columns:
            db.session.execute(text("ALTER TABLE post ADD COLUMN category_id INTEGER"))
        db.session.commit()


ensure_schema_compatibility()


# Form for creating a blog post
class PostForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    content = TextAreaField('Content', validators=[DataRequired()])
    category_id = SelectField('Category', coerce=int, validators=[Optional()])
    tags = StringField('Tags (comma-separated)')


# Form for submitting a comment
class CommentForm(FlaskForm):
    author = StringField('Name', validators=[DataRequired()])
    body = TextAreaField('Comment', validators=[DataRequired()])


# Form for creating a category
class CategoryForm(FlaskForm):
    name = StringField('Category Name', validators=[DataRequired()])


# Home page — supports search (?q=) and category filter (?category=)
@app.route('/')
def index():
    query = request.args.get('q', '').strip()
    category_id = request.args.get('category', type=int)

    posts_query = Post.query

    if query:
        posts_query = posts_query.filter(
            Post.title.ilike(f'%{query}%') | Post.content.ilike(f'%{query}%')
        )
    if category_id:
        posts_query = posts_query.filter_by(category_id=category_id)

    posts = posts_query.order_by(Post.date_posted.desc()).all()
    categories = Category.query.all()
    return render_template('index.html', posts=posts, categories=categories,
                           query=query, selected_category=category_id)


# View single post — increments views, handles comment submission
@app.route('/post/<int:id>', methods=['GET', 'POST'])
def post_detail(id):
    post = Post.query.get_or_404(id)
    form = CommentForm()

    if form.validate_on_submit():
        comment = Comment(
            author=form.author.data,
            body=form.body.data,
            post_id=post.id
        )
        db.session.add(comment)
        db.session.commit()
        return redirect(url_for('post_detail', id=id))

    post.views += 1
    db.session.commit()

    return render_template('post_detail.html', post=post, form=form)


# Create new post
@app.route('/create', methods=['GET', 'POST'])
def create_post():
    form = PostForm()
    form.category_id.choices = [(0, '— None —')] + [(c.id, c.name) for c in Category.query.all()]

    if form.validate_on_submit():
        new_post = Post(
            title=form.title.data,
            content=form.content.data,
            category_id=form.category_id.data if form.category_id.data != 0 else None
        )

        if form.tags.data:
            tag_names = [t.strip().lower() for t in form.tags.data.split(',') if t.strip()]
            for name in tag_names:
                tag = Tag.query.filter_by(name=name).first()
                if not tag:
                    tag = Tag(name=name)
                    db.session.add(tag)
                new_post.tags.append(tag)

        db.session.add(new_post)
        db.session.commit()
        return redirect(url_for('index'))

    return render_template('create_post.html', form=form)


# Filter posts by tag
@app.route('/tag/<string:name>')
def posts_by_tag(name):
    tag = Tag.query.filter_by(name=name).first_or_404()
    posts = tag.posts.order_by(Post.date_posted.desc()).all()
    categories = Category.query.all()
    return render_template('index.html', posts=posts, categories=categories,
                           tag=tag, query='', selected_category=None)


# Manage categories page
@app.route('/categories', methods=['GET', 'POST'])
def manage_categories():
    form = CategoryForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name))
            db.session.commit()
        return redirect(url_for('manage_categories'))
    categories = Category.query.order_by(Category.name).all()
    return render_template('categories.html', form=form, categories=categories)


# Delete a category
@app.route('/categories/<int:id>/delete', methods=['POST'])
def delete_category(id):
    cat = Category.query.get_or_404(id)
    db.session.delete(cat)
    db.session.commit()
    return redirect(url_for('manage_categories'))


# ---------------- API ROUTES ---------------- #

# Get all posts
@app.route('/api/posts', methods=['GET'])
def get_all_posts():
    posts = Post.query.all()
    return jsonify([{
        "id": p.id,
        "title": p.title,
        "content": p.content,
        "date_posted": p.date_posted,
        "views": p.views,
        "category": p.category.name if p.category else None,
        "tags": [t.name for t in p.tags]
    } for p in posts])


# Create post via API
@app.route('/api/posts', methods=['POST'])
def create_post_api():
    data = request.get_json()
    new_post = Post(title=data['title'], content=data['content'])
    db.session.add(new_post)
    db.session.commit()
    return jsonify({"id": new_post.id, "title": new_post.title}), 201


# Get single post
@app.route('/api/posts/<int:id>', methods=['GET'])
def get_post(id):
    post = Post.query.get_or_404(id)
    return jsonify({
        "id": post.id,
        "title": post.title,
        "content": post.content,
        "date_posted": post.date_posted,
        "views": post.views,
        "category": post.category.name if post.category else None,
        "tags": [t.name for t in post.tags],
        "comments": [{"author": c.author, "body": c.body, "date": c.date_posted} for c in post.comments]
    })


# Update post
@app.route('/api/posts/<int:id>', methods=['PUT'])
def update_post(id):
    data = request.get_json()
    post = Post.query.get_or_404(id)
    post.title = data['title']
    post.content = data['content']
    db.session.commit()
    return jsonify({"id": post.id, "title": post.title, "content": post.content})


# Delete post
@app.route('/api/posts/<int:id>', methods=['DELETE'])
def delete_post(id):
    post = Post.query.get_or_404(id)
    db.session.delete(post)
    db.session.commit()
    return jsonify({"message": f"Post {id} deleted successfully"})


# Get comments for a post
@app.route('/api/posts/<int:id>/comments', methods=['GET'])
def get_comments(id):
    post = Post.query.get_or_404(id)
    return jsonify([{
        "id": c.id,
        "author": c.author,
        "body": c.body,
        "date_posted": c.date_posted
    } for c in post.comments])


# Add a comment via API
@app.route('/api/posts/<int:id>/comments', methods=['POST'])
def add_comment(id):
    post = Post.query.get_or_404(id)
    data = request.get_json()
    comment = Comment(author=data['author'], body=data['body'], post_id=post.id)
    db.session.add(comment)
    db.session.commit()
    return jsonify({"id": comment.id, "author": comment.author, "body": comment.body}), 201


# Get all categories
@app.route('/api/categories', methods=['GET'])
def get_categories():
    return jsonify([{"id": c.id, "name": c.name} for c in Category.query.all()])


# Create category
@app.route('/api/categories', methods=['POST'])
def create_category():
    data = request.get_json()
    if not data or not data.get('name'):
        return jsonify({"error": "Name is required"}), 400
    if Category.query.filter_by(name=data['name']).first():
        return jsonify({"error": "Category already exists"}), 409
    cat = Category(name=data['name'])
    db.session.add(cat)
    db.session.commit()
    return jsonify({"id": cat.id, "name": cat.name}), 201


# Run Flask app
if __name__ == "__main__":
    app.run(debug=True)